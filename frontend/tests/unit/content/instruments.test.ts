import { AnimationMixer, Box3, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { modelFiles } from '../support/files';

// The story's musicians at their instruments: each plays its clip with their hands on it.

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

describe("the story's musicians", () => {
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
