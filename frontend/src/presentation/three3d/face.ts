import {
  Box3,
  BufferAttribute,
  type BufferGeometry,
  type Color,
  Mesh,
  type Object3D,
  SphereGeometry,
  Vector3,
} from 'three';
import type { Expression } from '../../domain';
import { toonMaterial } from './look';

/**
 * Faces in 3D (an `expression` effect). A character's face is parts of its body mesh told apart by
 * their materials (asset contract, docs/ARCHITECTURE.md section 8): `eyes` (the whites), `pupils`,
 * `eye-shine`, `eyelids`, `brows` and `mouth`. Each expression other than `neutral` is a morph
 * target made here, once per model file, from those parts' own vertices; a model without eyes has
 * no expressions and keeps its face. `surprised` opens the eyes wide (whites larger, pupils
 * smaller), lifts the lids and the brows, shrinks the smile and opens the mouth: a small dark
 * oval, `face_mouth_open`, on the head bone where the smile is, drawn only while surprised.
 * While a character says a line its mouth flaps (`setTalk`): that oval opens and shuts a few times
 * a second, and a `jaw` node (a beak's lower half, a hinged chin) swings open about its x. A model
 * may model its own `face_mouth_open` (a dark mesh in its mouth), which is used instead of the oval.
 */

/** The morph target each expression other than neutral is drawn with, by its name. */
export const FACE_MORPHS: readonly Exclude<Expression, 'neutral'>[] = ['surprised'];
/** The morph target name for natural eye blinking (stored alongside expressions). */
export const BLINK_MORPH = 'blink';
/** The open mouth's node, on the head bone. */
export const OPEN_MOUTH = 'face_mouth_open';
/** How long a face takes to change from one expression to the next, in ms. */
export const EXPRESSION_MS = 220;

/** How much wider the eyes open, how much smaller the pupils get, in a surprised face. */
const WIDE = 1.18;
const PUPIL = 0.72;

/** Each part's offset from its neutral place, for one vertex at `p` (mesh space, metres). */
type Morph = (p: Vector3, eye: Vector3, size: number) => Vector3;

const scaleAbout = (p: Vector3, centre: Vector3, by: number) => p.clone().sub(centre).multiplyScalar(by).add(centre);
const squashY = (p: Vector3, centre: Vector3, by: number) =>
  new Vector3(p.x, centre.y + (p.y - centre.y) * by, p.z);

/**
 * Adds the expressions and natural blink to a loaded character model (the template its copies are
 * cloned from): morph targets on its face's parts and the open mouth. True when it has a face to change.
 */
export function addFace(model: Object3D): boolean {
  model.updateMatrixWorld(true);
  // A model may model its own open mouth (a `face_mouth_open` node, shut until it talks or is surprised).
  const own = model.getObjectByName(OPEN_MOUTH);
  if (own) own.visible = false;
  const parts = new Map<string, Mesh>();
  model.traverse((object) => {
    if (!(object instanceof Mesh) || Array.isArray(object.material)) return;
    const name = (object.material as { name?: string }).name ?? '';
    if (['eyes', 'pupils', 'eye-shine', 'eyelids', 'brows', 'mouth'].includes(name)) parts.set(name, object);
  });
  const whites = parts.get('eyes');
  if (!whites) return false;
  // Each eye's centre and size, from the whites: the eye on the side of a vertex is the one it moves with.
  const sides = eyeCentres(whites.geometry);
  if (!sides) return false;
  const eyeOf = (p: Vector3) => (p.x < 0 ? sides.left : sides.right);
  const size = sides.size;
  const smile = parts.get('mouth') ? smileOf(parts.get('mouth')!.geometry, sides) : null;
  const surprisedMorphs: Record<string, Morph> = {
    eyes: (p, eye) => scaleAbout(p, eye, WIDE),
    'eye-shine': (p, eye) => scaleAbout(p, eye, WIDE),
    // Smaller about their own centre, which moves out with the wider eye.
    pupils: (p, eye) => {
      const own = pupilCentres.get(p.x < 0 ? 'left' : 'right') ?? eye;
      return scaleAbout(p, own, PUPIL).add(scaleAbout(own, eye, WIDE).sub(own));
    },
    eyelids: (p, eye, s) => scaleAbout(p, eye, WIDE).add(new Vector3(0, 0.22 * s, 0)),
    brows: (p, _eye, s) => p.clone().add(new Vector3(0, 0.3 * s, -0.04 * s)),
    // The smile closes up to its middle, under the open mouth.
    mouth: (p) => (smile && smile.has(p) ? scaleAbout(p, smile.centre, 0.35) : p.clone()),
  };
  const blinkMorphs: Record<string, Morph> = {
    eyes: (p, eye) => squashY(p, eye, 0.08),
    pupils: (p, eye) => squashY(p, eye, 0.08),
    'eye-shine': (p, eye) => squashY(p, eye, 0.08),
    eyelids: (p, _eye, s) => p.clone().add(new Vector3(0, -0.42 * s, 0.02 * s)),
    brows: (p, _eye, s) => p.clone().add(new Vector3(0, -0.08 * s, 0)),
    mouth: (p) => p.clone(),
  };
  const pupils = parts.get('pupils');
  const pupilCentres = new Map<string, Vector3>();
  if (pupils) {
    const c = eyeCentres(pupils.geometry);
    if (c) {
      pupilCentres.set('left', c.left);
      pupilCentres.set('right', c.right);
    }
  }
  const deltaBuffer = (position: BufferAttribute, morph: Morph) => {
    const deltas = new Float32Array(position.count * 3);
    const p = new Vector3();
    for (let i = 0; i < position.count; i++) {
      p.fromBufferAttribute(position, i);
      const moved = morph(p, eyeOf(p), size);
      deltas.set([moved.x - p.x, moved.y - p.y, moved.z - p.z], i * 3);
    }
    return new BufferAttribute(deltas, 3);
  };
  for (const [name, mesh] of parts) {
    const geometry = mesh.geometry;
    if (geometry.morphAttributes.position?.length) continue;
    const position = geometry.getAttribute('position') as BufferAttribute;
    geometry.morphAttributes.position = [
      deltaBuffer(position, surprisedMorphs[name]!),
      deltaBuffer(position, blinkMorphs[name]!),
    ];
    geometry.morphTargetsRelative = true;
    mesh.updateMorphTargets();
    mesh.morphTargetDictionary = { surprised: 0, [BLINK_MORPH]: 1 };
  }
  if (smile && !own) openMouth(model, parts.get('mouth')!, smile, size);
  return true;
}

/** The centres of a part's left (x < 0) and right halves, and the height of the left one. */
function eyeCentres(geometry: BufferGeometry): { left: Vector3; right: Vector3; size: number } | null {
  const position = geometry.getAttribute('position');
  const left = new Box3();
  const right = new Box3();
  const p = new Vector3();
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i);
    (p.x < 0 ? left : right).expandByPoint(p);
  }
  if (left.isEmpty() || right.isEmpty()) return null;
  return { left: left.getCenter(new Vector3()), right: right.getCenter(new Vector3()), size: left.max.y - left.min.y };
}

/**
 * The smile: the mouth's vertices between the eyes across (not the whiskers on the cheeks) and in
 * the lower half of that middle (not the line up to the nose), with their centre.
 */
function smileOf(
  geometry: BufferGeometry,
  eyes: { left: Vector3; right: Vector3 },
): { centre: Vector3; width: number; has: (p: Vector3) => boolean } | null {
  const position = geometry.getAttribute('position');
  const half = (eyes.right.x - eyes.left.x) / 2;
  const p = new Vector3();
  const middle = new Box3();
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i);
    if (Math.abs(p.x) < 0.75 * half) middle.expandByPoint(p);
  }
  if (middle.isEmpty()) return null;
  const top = middle.min.y + 0.5 * (middle.max.y - middle.min.y);
  const has = (q: Vector3) => Math.abs(q.x) < 0.75 * half && q.y <= top;
  const smile = new Box3();
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i);
    if (has(p)) smile.expandByPoint(p);
  }
  if (smile.isEmpty()) return null;
  const centre = smile.getCenter(new Vector3());
  centre.z = smile.max.z;
  return { centre, width: smile.max.x - smile.min.x, has };
}

/** A dark oval where the smile is, on the bone the head's anchor rides, hidden until surprised. */
function openMouth(model: Object3D, mouth: Mesh, smile: { centre: Vector3; width: number }, size: number): void {
  const head = model.getObjectByName('anchor_head')?.parent ?? model;
  const oval = new Mesh(new SphereGeometry(1, 16, 12), toonMaterial((mouth.material as { color?: Color }).color?.clone()));
  oval.name = OPEN_MOUTH;
  // A small "o", about a fifth of an eye high, flat against the muzzle where the smile was.
  const across = Math.min(0.2 * smile.width, 0.2 * size);
  oval.scale.set(across, 1.3 * across, 0.12 * across);
  const at = smile.centre.clone().add(new Vector3(0, 0, -0.05 * across)).applyMatrix4(mouth.matrixWorld);
  oval.position.copy(head.worldToLocal(at));
  oval.visible = false;
  head.add(oval);
}

/**
 * Shows `weight` (0..1) of `expression` on a model's face: its morph target on the face's parts
 * and, for surprised, the open mouth scaled by it. Neutral is weight 0 of every other one.
 */
export function showFace(model: Object3D, expression: Expression, weight: number): void {
  model.traverse((object) => {
    if (object instanceof Mesh && object.morphTargetInfluences && object.morphTargetDictionary) {
      for (const name of FACE_MORPHS) {
        const i = object.morphTargetDictionary[name];
        if (i !== undefined) object.morphTargetInfluences[i] = name === expression ? weight : 0;
      }
    }
    if (object.name === OPEN_MOUTH) {
      object.userData.expression = expression === 'surprised' ? weight : 0;
      drawMouth(object);
    }
  });
}

/** How far a talking jaw (a `jaw` node: a beak's lower half, a hinged chin) swings open, in radians. */
export const JAW_OPEN = 0.35;
/** The node a model may hinge its mouth on, opened about its own x axis while it talks. */
export const JAW = 'jaw';

/**
 * Opens a talking character's mouth `open` of the way (0 = shut, 1 = wide): the open mouth oval
 * the face made, at the larger of this and its expression, and a `jaw` node swung open about its x.
 */
export function setTalk(model: Object3D, open: number): void {
  model.traverse((object) => {
    if (object.name === OPEN_MOUTH) {
      object.userData.talk = open;
      drawMouth(object);
    } else if (object.name === JAW) {
      const base = (object.userData.baseX ??= object.rotation.x) as number;
      object.rotation.x = base + JAW_OPEN * open;
    }
  });
}

/**
 * How open a talking mouth is `ms` into a line: a flap a few times a second, as syllables go,
 * louder and softer over a word or two, never quite shut. `seed` (0..1) staggers speakers.
 */
export function talkOpen(ms: number, seed = 0): number {
  const t = ms / 1000;
  const syllable = Math.abs(Math.sin(Math.PI * 4.6 * t + 6.28 * seed));
  const phrase = 0.65 + 0.35 * Math.sin(2 * Math.PI * 1.1 * t + 3.1 * seed);
  return Math.min(1, 0.12 + 0.88 * syllable * phrase);
}

/** How much bigger than the surprised "o" a mouth talking at full open is: big enough to read at the room's distance. */
export const TALK_SIZE = 1.6;

/** The open mouth at the larger of its expression's weight and its talking. */
function drawMouth(oval: Object3D): void {
  const w = Math.max((oval.userData.expression as number) ?? 0, TALK_SIZE * ((oval.userData.talk as number) ?? 0));
  oval.userData.weight = w;
  oval.visible = w > 0.01;
  const base = (oval.userData.base ??= oval.scale.clone()) as Vector3;
  oval.scale.copy(base).multiplyScalar(Math.max(w, 1e-3));
}

/** Drives a character's blink morph (0 = open, 1 = closed) without disturbing expressions. */
export function setBlink(model: Object3D, weight: number): void {
  model.traverse((object) => {
    if (object instanceof Mesh && object.morphTargetInfluences && object.morphTargetDictionary) {
      const i = object.morphTargetDictionary[BLINK_MORPH];
      if (i !== undefined) object.morphTargetInfluences[i] = weight;
    }
  });
}
