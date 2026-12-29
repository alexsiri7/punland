import { AnimationClip, AnimationMixer, Bone, Box3, Group, LoopOnce, NumberKeyframeTrack, type Object3D, PropertyBinding, Quaternion, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { Actor, splitClip, upperBones } from '../../src/presentation/three3d/actor';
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

// Where the instruments that stand on the floor are to their player (at the origin, facing +Z) in
// metres: ARCHITECTURE.md section 8's stance, with the faces measured on the models.
/** object/drum-kit's struck faces, 0.40 m ahead: centre and radius. Snare, rack tom, hi-hat, floor tom, crash. */
const DRUM_FACES: [Vector3, number][] = [
  [new Vector3(0.34, 0.646, 0.42), 0.13],
  [new Vector3(0.125, 0.769, 0.357), 0.07],
  [new Vector3(0.44, 0.874, 0.22), 0.135],
  [new Vector3(-0.34, 0.576, 0.32), 0.15],
  [new Vector3(-0.265, 1.03, 0.55), 0.215],
];
/** The tops of object/keyboard-stand's white keys, 0.42 m ahead. */
const KEYS = new Box3(new Vector3(-0.437, 0.91, 0.262), new Vector3(0.365, 0.91, 0.428));

const FROM_SURFACE: Record<string, (hand: Vector3) => number> = {
  drum: (hand) =>
    Math.min(
      ...DRUM_FACES.map(([c, r]) => Math.hypot(Math.max(0, Math.hypot(hand.x - c.x, hand.z - c.z) - r), hand.y - c.y)),
    ),
  keys: (hand) => KEYS.distanceToPoint(hand),
};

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
  it('rests in its pose instead of idle, and a model played whole talks standing', () => {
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
        const action = mixer.clipAction(clip);
        // A transition ends where the clip after it starts, not where it began: it plays once.
        if (clip.name === 'sit_down' || clip.name === 'stand_up') {
          action.setLoop(LoopOnce, 1);
          action.clampWhenFinished = true;
        }
        action.play();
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

  it('lands the hands of everyone who plays drums or keys on the instrument', async () => {
    const { characters, instruments } = loadContent();
    const loader = new GLTFLoader();
    const played = new Set<string>();
    for (const { id, model, plays } of Object.values(characters)) {
      const clips = new Set((plays ?? []).map((p) => instruments[p.instrument]?.clip ?? ''));
      for (const name of clips) {
        const fromSurface = FROM_SURFACE[name];
        if (!fromSurface) continue;
        played.add(name);
        const bytes = modelFiles[`models/characters/${model.replace('character/', '')}.glb`]!;
        const { scene, animations } = await loader.parseAsync(bytes.slice().buffer, '');
        const clip = animations.find((c) => c.name === name)!;
        const mixer = new AnimationMixer(scene);
        mixer.clipAction(clip).play();
        for (const side of ['l', 'r']) {
          const hand = scene.getObjectByName(`anchor_hand_${side}`)!;
          let nearest = Infinity;
          for (let i = 0; i < 32; i++) {
            mixer.setTime((i / 32) * clip.duration);
            scene.updateMatrixWorld(true);
            nearest = Math.min(nearest, fromSurface(hand.getWorldPosition(new Vector3())));
          }
          // A palm's thickness, and a little for the shortest arms.
          expect(nearest, `${id}:${name}:hand_${side}`).toBeLessThan(0.06);
        }
      }
    }
    expect([...played].sort()).toEqual(['drum', 'keys']);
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

// Scenes spec "Sitting and poses", #496: a biped plays in two layers, its legs and hips (the base)
// and its upper body from the spine up, each the matching half of a clip.
describe('the 3D renderer, animating the upper body over the base', () => {
  const loader = new GLTFLoader();
  const load = async (id: string) => {
    const gltf = await loader.parseAsync(modelFiles[`models/characters/${id}.glb`]!.slice().buffer, '');
    gltf.scene.animations = gltf.animations;
    return gltf.scene;
  };
  const bones = (clip: AnimationClip) => new Set(clip.tracks.map((t) => PropertyBinding.parseTrackName(t.name).nodeName));

  it('splits every clip into halves with no bone in both and no track lost', async () => {
    for (const id of ['protagonist', 'rival', 'edgar-caw']) {
      const scene = await load(id);
      const upper = upperBones(scene)!;
      expect(upper.has('spine') && upper.has('hand_r') && upper.has('head')).toBe(true);
      expect(upper.has('hips') || upper.has('thigh_l')).toBe(false);
      for (const clip of scene.animations) {
        const half = splitClip(clip, upper);
        const lower = bones(half.lower);
        for (const bone of bones(half.upper)) expect(lower.has(bone)).toBe(false);
        expect(half.lower.tracks.length + half.upper.tracks.length).toBe(clip.tracks.length);
      }
    }
  });

  const hipsY = (scene: Object3D) => scene.getObjectByName('hips')!.getWorldPosition(new Vector3()).y;

  it('talks seated: the hips stay at the seat while the upper body talks', async () => {
    const sitting = await load('edgar-caw');
    const talking = await load('edgar-caw');
    const still = new Actor(sitting, 'sit');
    const actor = new Actor(talking, 'sit');
    actor.play('talk');
    expect(actor.clip).toBe('sit');
    expect(actor.upper).toBe('talk');
    expect(actor.sits).toBe(true);
    for (let i = 0; i < 30; i++) {
      still.update(1 / 30);
      actor.update(1 / 30);
      sitting.updateMatrixWorld(true);
      talking.updateMatrixWorld(true);
      expect(hipsY(talking)).toBeCloseTo(hipsY(sitting), 4);
    }
    // Standing, the hips would be well above the seat.
    const standing = await load('edgar-caw');
    const stood = new Actor(standing);
    stood.play('talk');
    stood.update(1);
    standing.updateMatrixWorld(true);
    expect(hipsY(standing) - hipsY(sitting)).toBeGreaterThan(0.05);
    actor.play('idle');
    expect(actor.clip).toBe('sit');
    expect(actor.upper).toBe('sit');
  });

  it('walks holding something with its arms still, not swinging through it', async () => {
    const swing = async (holding: boolean) => {
      const scene = await load('rival');
      const actor = new Actor(scene);
      actor.hold(holding);
      actor.play('walk');
      expect(actor.upper).toBe(holding ? 'carry' : 'walk');
      actor.update(0.5);
      const arm = scene.getObjectByName('upper_arm_r')!;
      const first = arm.quaternion.clone();
      let most = 0;
      for (let i = 0; i < 30; i++) {
        actor.update(1 / 30);
        most = Math.max(most, arm.quaternion.angleTo(first));
      }
      return most;
    };
    const free = await swing(false);
    const holding = await swing(true);
    expect(free).toBeGreaterThan(0.2);
    expect(holding).toBeLessThan(free / 3);
  });

  it('plays carry while standing idle holding something, raising the hands, and lowers them when put away', async () => {
    const scene = await load('protagonist');
    const actor = new Actor(scene);
    const handY = () => {
      scene.updateMatrixWorld(true);
      return scene.getObjectByName('anchor_hand_r')!.getWorldPosition(new Vector3()).y;
    };
    actor.update(0.5);
    const idleY = handY();
    expect(actor.clip).toBe('idle');
    expect(actor.upper).toBe('idle');

    actor.hold(true);
    expect(actor.clip).toBe('idle');
    expect(actor.upper).toBe('carry');
    actor.update(0.5);
    expect(handY() - idleY).toBeGreaterThan(0.15);

    actor.play('walk');
    expect(actor.clip).toBe('walk');
    expect(actor.upper).toBe('carry');

    actor.play('idle');
    expect(actor.clip).toBe('idle');
    expect(actor.upper).toBe('carry');

    actor.hold(false);
    expect(actor.upper).toBe('idle');
    actor.update(0.5);
    expect(handY()).toBeCloseTo(idleY, 1);
  });

  it('plays an instrument with its upper body over standing idle', async () => {
    const actor = new Actor(await load('rival'), 'strum');
    expect(actor.clip).toBe('idle');
    expect(actor.upper).toBe('strum');
  });

  it('gestures once with the upper body, then goes back to the base clip', async () => {
    const actor = new Actor(await load('rival'));
    actor.gesture('use');
    expect(actor.clip).toBe('idle');
    expect(actor.upper).toBe('use');
    for (let i = 0; i < 120; i++) actor.update(1 / 30);
    expect(actor.upper).toBe('idle');
  });

  it('keeps both feet planted on the floor with zero sliding during standing clips', async () => {
    for (const id of ['protagonist', 'bartender', 'rival', 'sheryl-caw']) {
      const scene = await load(id);
      scene.position.set(1.8, 0.1, -0.7);
      scene.rotation.y = 0.9;
      scene.scale.setScalar(0.9);
      scene.updateMatrixWorld(true);
      const inv = scene.matrixWorld.clone().invert();
      const footL = scene.getObjectByName('foot_l')!;
      const footR = scene.getObjectByName('foot_r')!;
      const restL = footL.getWorldPosition(new Vector3()).applyMatrix4(inv);
      const restR = footR.getWorldPosition(new Vector3()).applyMatrix4(inv);
      const actor = new Actor(scene);

      for (const clip of ['idle', 'talk', 'listen', 'bored', 'smug'] as const) {
        actor.play(clip);
        for (let i = 0; i < 45; i++) {
          actor.update(1 / 30);
          scene.updateMatrixWorld(true);
          const curL = footL.getWorldPosition(new Vector3()).applyMatrix4(inv);
          const curR = footR.getWorldPosition(new Vector3()).applyMatrix4(inv);
          expect(curL.distanceTo(restL), `${id}:${clip}:foot_l@f${i}`).toBeLessThan(0.002);
          expect(curR.distanceTo(restR), `${id}:${clip}:foot_r@f${i}`).toBeLessThan(0.002);
        }
      }
    }
  });

  it('keeps the stance foot grounded on the floor throughout walk cycles without floating', async () => {
    for (const id of ['protagonist', 'bartender', 'cop', 'rival']) {
      const scene = await load(id);
      scene.updateMatrixWorld(true);
      const inv = scene.matrixWorld.clone().invert();
      const footL = scene.getObjectByName('foot_l')!;
      const footR = scene.getObjectByName('foot_r')!;
      const restY = Math.min(
        footL.getWorldPosition(new Vector3()).applyMatrix4(inv).y,
        footR.getWorldPosition(new Vector3()).applyMatrix4(inv).y,
      );
      const actor = new Actor(scene);
      actor.play('walk');
      for (let i = 0; i < 60; i++) {
        actor.update(1 / 30);
        scene.updateMatrixWorld(true);
        const lowY = Math.min(
          footL.getWorldPosition(new Vector3()).applyMatrix4(inv).y,
          footR.getWorldPosition(new Vector3()).applyMatrix4(inv).y,
        );
        expect(Math.abs(lowY - restY), `${id}:walk@f${i}`).toBeLessThan(0.002);
      }
    }
  });
});
