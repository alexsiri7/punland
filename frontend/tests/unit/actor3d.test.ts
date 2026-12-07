import { AnimationClip, AnimationMixer, Bone, Group, NumberKeyframeTrack, Quaternion } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { Actor } from '../../src/presentation/three3d/actor';
import { modelFiles } from './support/files';

// Character animation in 3D: each placed model plays its clips with a mixer of its own, and a
// clip the model lacks falls back to idle (asset contract: only idle and walk are required).

function character(...clips: string[]): Group {
  const model = new Group();
  const torso = new Group();
  torso.name = 'torso';
  model.add(torso);
  model.animations = clips.map(
    (name) => new AnimationClip(name, 1, [new NumberKeyframeTrack('torso.position[y]', [0, 1], [0, 1])]),
  );
  return model;
}

describe('the 3D renderer, animating a model', () => {
  it('starts idle and plays the clip it is told', () => {
    const actor = new Actor(character('idle', 'walk', 'pickup'));
    expect(actor.clip).toBe('idle');
    actor.play('walk');
    expect(actor.clip).toBe('walk');
    actor.play('pickup');
    expect(actor.clip).toBe('pickup');
  });

  it('falls back to idle for a clip the model lacks', () => {
    const actor = new Actor(character('idle', 'walk'));
    actor.play('walk');
    actor.play('talk');
    expect(actor.clip).toBe('idle');
  });

  // Scenes spec, "Sitting and poses": a placement's pose is played wherever idle would be.
  it('rests in its pose instead of idle, and talks standing', () => {
    const actor = new Actor(character('idle', 'walk', 'talk', 'sit'), 'sit');
    expect(actor.clip).toBe('sit');
    actor.play('talk');
    expect(actor.clip).toBe('talk');
    actor.play('idle');
    expect(actor.clip).toBe('sit');
  });

  it('stands idle in a pose its model lacks', () => {
    const actor = new Actor(character('idle', 'walk'), 'sit');
    expect(actor.clip).toBe('idle');
  });

  it('cross-fades into the next clip', () => {
    const model = character('idle', 'walk');
    const actor = new Actor(model);
    actor.update(0.5);
    actor.play('walk');
    actor.update(0.05);
    const mixing = model.children[0]!.position.y;
    actor.update(0.2);
    // Both clips move the torso the same way; mid-fade it is still moving, once faded it follows walk alone.
    expect(mixing).toBeGreaterThan(0);
    expect(model.children[0]!.position.y).toBeCloseTo(0.25, 5);
  });

  it('plays exported character clips smoothly with no antipodal quaternion flips or tangent spikes', async () => {
    const loader = new GLTFLoader();
    for (const id of ['protagonist', 'bartender', 'sheryl-caw', 'rival', 'cop']) {
      const bytes = modelFiles[`models/characters/${id}.glb`]!;
      const gltf = await loader.parseAsync(bytes.slice().buffer, '');
      for (const clip of gltf.animations) {
        const mixer = new AnimationMixer(gltf.scene);
        mixer.clipAction(clip).play();
        const prev = new Map<string, Quaternion>();
        const steps = Math.max(20, Math.round(clip.duration * 24));
        for (let i = 0; i <= steps; i++) {
          mixer.setTime((i / steps) * clip.duration);
          gltf.scene.traverse((obj) => {
            if (!(obj instanceof Bone)) return;
            const last = prev.get(obj.name);
            if (last) {
              const deltaDeg = (last.angleTo(obj.quaternion) * 180) / Math.PI;
              expect(deltaDeg, `${id}:${clip.name}:${obj.name}@f${i}`).toBeLessThan(35);
            }
            prev.set(obj.name, obj.quaternion.clone());
          });
        }
      }
    }
  });

  it('gives every character model sit plus stage performance clips (strum, sing, drum, keys)', async () => {
    const { readGlb } = await import('../../src/assets/glb');
    const characterFiles = Object.entries(modelFiles).filter(([path]) => path.startsWith('models/characters/'));
    expect(characterFiles.length).toBeGreaterThanOrEqual(41);
    for (const [path, bytes] of characterFiles) {
      const clips = new Set(readGlb(bytes).animations);
      for (const expected of ['sit', 'strum', 'sing', 'drum', 'keys']) {
        expect(clips.has(expected), `${path} missing clip "${expected}"`).toBe(true);
      }
    }
  });
});

// Scenes spec, "Click to walk": a walker's feet keep to the floor (#492).
describe('the 3D renderer, pacing a walk', () => {
  function biped(hipHeight: number, speed?: number): Group {
    const model = character('idle', 'walk', 'run');
    const hips = new Bone();
    hips.name = 'hips';
    hips.position.y = hipHeight;
    model.add(hips);
    if (speed !== undefined) model.animations.find((c) => c.name === 'walk')!.userData = { speed };
    return model;
  }

  it("plays walk at the pace over the ground divided by the clip's own speed (its extras.speed)", () => {
    const actor = new Actor(biped(0.62, 1.25));
    actor.play('walk');
    actor.setPace(1.5);
    expect(actor.timeScale).toBeCloseTo(1.5 / 1.25);
    actor.setPace(0.625);
    expect(actor.timeScale).toBeCloseTo(0.5);
  });

  it("reckons a clip's own speed from the hip height when the clip doesn't say", () => {
    const actor = new Actor(biped(0.62));
    expect(actor.clipSpeed('walk')).toBeCloseTo(2.1 * 0.62);
    actor.setPace(1.5);
    actor.play('walk');
    expect(actor.timeScale).toBeCloseTo(1.5 / (2.1 * 0.62));
    actor.play('run');
    expect(actor.timeScale).toBeCloseTo(1.5 / (4.9 * 0.62));
  });

  it('plays its own rate with no pace, and never a jump as a walk', () => {
    const actor = new Actor(biped(0.62, 1.25));
    actor.play('walk');
    expect(actor.timeScale).toBe(1);
    actor.setPace(100);
    expect(actor.timeScale).toBeLessThanOrEqual(2.5);
    actor.play('idle');
    expect(actor.timeScale).toBe(1);
  });
});
