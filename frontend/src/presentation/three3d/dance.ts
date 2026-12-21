import { AnimationClip, type Object3D, Quaternion, QuaternionKeyframeTrack, Vector3, VectorKeyframeTrack } from 'three';

/**
 * The dances (schema 1.100: a `dance`, `disco` or `twist` pose or `perform`), made from a biped's own
 * `idle` clip rather than baked into its file: every biped has the same bones (art/blender/lib/rig.py),
 * so one routine fits them all, and a new character can dance as it is. Each is a loop of four beats at
 * the party's 120 a minute (art/sound/murder-on-the-dance-floor.py), its feet kept to the floor.
 */
export const DANCES = ['dance', 'disco', 'twist'] as const;
export type DanceName = (typeof DANCES)[number];

/** Whether `name` is one of the dances made here. */
export function isDance(name: string): name is DanceName {
  return (DANCES as readonly string[]).includes(name);
}

/** One loop, in seconds: four beats at 120 a minute. */
export const DANCE_S = 2;
/** Keys in a loop; the last is the first again. */
const KEYS = 32;
const RAD = Math.PI / 180;

/** The body at one moment, in the character's own axes: x to its left, y up, z the way it faces. Lengths are in hip heights, angles in degrees. */
interface Step {
  /** The hips, from where they stand. */
  hips: { x: number; y: number; yaw: number; roll: number };
  /** The chest, against the hips. */
  chest: { yaw: number; roll: number; pitch: number };
  head: { yaw: number; roll: number; pitch: number };
  /** Which way the upper arm and the forearm point, for each side. */
  arms: Record<Side, [Dir, Dir]>;
  /** How far each foot is off the floor, and how far out to its own side. */
  feet: Record<Side, { up: number; out: number; yaw: number }>;
}
type Side = 'l' | 'r';
type Dir = readonly [number, number, number];
const SIDES = ['l', 'r'] as const;
const sign = (side: Side) => (side === 'l' ? 1 : -1);

const wave = (beats: number, every: number, from = 0) => Math.sin((2 * Math.PI * (beats - from)) / every);
/** 0 to 1 and back over each beat, 1 on the beat. */
const pulse = (beats: number) => 0.5 + 0.5 * Math.cos(2 * Math.PI * beats);
const smooth = (x: number) => {
  const t = Math.min(1, Math.max(0, x));
  return t * t * (3 - 2 * t);
};
const mix = (a: Dir, b: Dir, t: number): Dir => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
/** The same way on the other side of the body. */
const on = (side: Side, dir: Dir): Dir => [dir[0] * sign(side), dir[1], dir[2]];

const ROUTINES: Record<DanceName, (beats: number) => Step> = {
  // Step and tap, side to side, elbows pumping.
  dance: (b) => {
    const side = wave(b, 4);
    const pump = wave(b, 2);
    const arm = (s: Side): [Dir, Dir] => {
      const up = 0.5 + 0.5 * pump * sign(s);
      return [on(s, mix([0.62, -0.75, -0.25], [0.7, -0.5, 0.45], up)), on(s, mix([0.2, 0.1, 1], [0.05, 0.85, 0.6], up))];
    };
    const tap = (s: Side) => Math.max(0, -side * sign(s)) * 0.5 * (1 - pulse(b));
    return {
      hips: { x: 0.13 * side, y: -0.09 + 0.06 * (1 - pulse(b)), yaw: 6 * side, roll: 5 * side },
      chest: { yaw: -14 * pump, roll: -8 * side, pitch: 4 },
      head: { yaw: 6 * side, roll: 6 * side, pitch: 7 * pulse(b) },
      arms: { l: arm('l'), r: arm('r') },
      feet: { l: { up: 0.22 * tap('l'), out: 0.1, yaw: 8 }, r: { up: 0.22 * tap('r'), out: 0.1, yaw: 8 } },
    };
  },
  // One arm up to the lights and down across the hips, the other hand on the hip; then the other side.
  disco: (b) => {
    // The first two beats are the right arm's, the next two the left's.
    const right = smooth((wave(b, 4, 0) + 0.25) * 2);
    // Up on the beat, down on the next.
    const up = smooth(0.5 + 0.9 * Math.cos(Math.PI * (b - 0.5)));
    const point = (s: Side): [Dir, Dir] => [on(s, mix([0.55, -0.75, 0.5], [0.72, 0.68, 0.2], up)), on(s, mix([-0.35, -0.6, 0.8], [0.62, 0.8, 0.15], up))];
    const rest: [Dir, Dir] = [
      [0.8, -0.6, -0.2],
      [-0.45, -0.75, 0.55],
    ];
    const arm = (s: Side): [Dir, Dir] => {
      const lead = s === 'r' ? right : 1 - right;
      const p = point(s);
      return [mix(on(s, rest[0]), p[0], lead), mix(on(s, rest[1]), p[1], lead)];
    };
    const lean = 2 * right - 1;
    return {
      hips: { x: 0.12 * lean * (0.4 + 0.6 * up), y: -0.1 + 0.07 * up, yaw: -8 * lean, roll: 9 * lean * up },
      chest: { yaw: 14 * lean * (1 - up), roll: -11 * lean * up, pitch: 3 },
      head: { yaw: -16 * lean * up, roll: 0, pitch: -8 * up + 6 * (1 - up) },
      arms: { l: arm('l'), r: arm('r') },
      feet: { l: { up: 0.06 * (1 - up) * right, out: 0.18, yaw: 14 }, r: { up: 0.06 * (1 - up) * (1 - right), out: 0.18, yaw: 14 } },
    };
  },
  // Hips one way, shoulders the other, going down and coming up again.
  twist: (b) => {
    const turn = wave(b, 1);
    const down = 0.5 - 0.5 * Math.cos((2 * Math.PI * b) / 4);
    const arm = (s: Side): [Dir, Dir] => {
      const fore = 0.5 + 0.5 * turn * sign(s);
      return [on(s, mix([0.75, -0.6, -0.35], [0.7, -0.55, 0.45], fore)), on(s, mix([0.25, 0.15, 0.95], [-0.15, 0.35, 0.95], fore))];
    };
    return {
      hips: { x: 0, y: -0.08 - 0.16 * down, yaw: 22 * turn, roll: 0 },
      chest: { yaw: -40 * turn, roll: 4 * wave(b, 4), pitch: 5 + 7 * down },
      head: { yaw: 18 * turn, roll: 5 * wave(b, 4), pitch: -4 * down },
      arms: { l: arm('l'), r: arm('r') },
      feet: { l: { up: 0, out: 0.12, yaw: 6 + 16 * turn }, r: { up: 0, out: 0.12, yaw: 6 - 16 * turn } },
    };
  },
};

/** A bone (or a node between bones) of the skeleton, posed apart from the model itself. */
interface Joint {
  name: string;
  parent: number;
  position: Vector3;
  quaternion: Quaternion;
}

/** Its skeleton standing as its `idle` clip starts, parents first; every node under the model, so nothing between two bones is missed. */
function standing(object: Object3D, idle: AnimationClip): Joint[] {
  const joints: Joint[] = [];
  const at = new Map<Object3D, number>();
  object.traverse((node) => {
    if (node === object) return;
    const track = (property: string) => idle.tracks.find((t) => t.name === `${node.name}.${property}`)?.values;
    const p = track('position');
    const q = track('quaternion');
    at.set(node, joints.length);
    joints.push({
      name: node.name,
      parent: at.get(node.parent!) ?? -1,
      position: p ? new Vector3(p[0], p[1], p[2]) : node.position.clone(),
      quaternion: q ? new Quaternion(q[0], q[1], q[2], q[3]) : node.quaternion.clone(),
    });
  });
  return joints;
}

/** Where a joint is and how it is turned, in the model's axes. */
function world(joints: readonly Joint[], index: number): { position: Vector3; quaternion: Quaternion } {
  const position = new Vector3();
  const quaternion = new Quaternion();
  for (let i = index; i >= 0; i = joints[i]!.parent) {
    position.applyQuaternion(joints[i]!.quaternion).add(joints[i]!.position);
    quaternion.premultiply(joints[i]!.quaternion);
  }
  return { position, quaternion };
}

/** Turns a joint by `turn`, given in the model's axes. */
function turned(joints: Joint[], index: number, turn: Quaternion): void {
  const joint = joints[index]!;
  const parent = joint.parent >= 0 ? world(joints, joint.parent).quaternion : new Quaternion();
  joint.quaternion.premultiply(parent.clone().invert().multiply(turn).multiply(parent));
}

/** Turns a joint so that `child`, a joint under it, is `dir` of it. */
function aimed(joints: Joint[], index: number, child: number, dir: Vector3): void {
  const from = world(joints, child).position.sub(world(joints, index).position);
  if (from.lengthSq() < 1e-10 || dir.lengthSq() < 1e-10) return;
  turned(joints, index, new Quaternion().setFromUnitVectors(from.normalize(), dir.clone().normalize()));
}

const X = new Vector3(1, 0, 0);
const Y = new Vector3(0, 1, 0);
const Z = new Vector3(0, 0, 1);
/** A turn from yaw, roll and pitch in degrees; `roll` leans to the character's left, `pitch` forward. */
function lean({ yaw = 0, roll = 0, pitch = 0 }: { yaw?: number; roll?: number; pitch?: number }): Quaternion {
  return new Quaternion()
    .setFromAxisAngle(Y, yaw * RAD)
    .multiply(new Quaternion().setFromAxisAngle(Z, -roll * RAD))
    .multiply(new Quaternion().setFromAxisAngle(X, pitch * RAD));
}

/** The dances made so far, by the `idle` clip they come from, which the copies of a model share. */
const made = new WeakMap<AnimationClip, Map<DanceName, AnimationClip | null>>();

/** The model's own dance `name`, made the first time it is asked for; null for a model that isn't a biped or has no `idle`. */
export function danceClip(object: Object3D, name: DanceName): AnimationClip | null {
  const idle = AnimationClip.findByName(object.animations, 'idle');
  if (!idle) return null;
  let clips = made.get(idle);
  if (!clips) made.set(idle, (clips = new Map()));
  let clip = clips.get(name);
  if (clip === undefined) clips.set(name, (clip = choreographed(object, idle, name)));
  return clip;
}

function choreographed(object: Object3D, idle: AnimationClip, name: DanceName): AnimationClip | null {
  const rest = standing(object, idle);
  const find = (bone: string) => rest.findIndex((j) => j.name === bone);
  const trunk = { hips: find('hips'), spine: find('spine'), chest: find('chest'), head: find('head') };
  const limb = (s: Side) => ({
    upperArm: find(`upper_arm_${s}`),
    forearm: find(`forearm_${s}`),
    hand: find(`hand_${s}`),
    thigh: find(`thigh_${s}`),
    shin: find(`shin_${s}`),
    foot: find(`foot_${s}`),
  });
  const limbs = { l: limb('l'), r: limb('r') };
  if ([...Object.values(trunk), ...Object.values(limbs.l), ...Object.values(limbs.r)].some((i) => i < 0)) return null;

  const hipsAt = world(rest, trunk.hips).position;
  const height = hipsAt.y;
  if (!(height > 0)) return null;
  const feet = { l: world(rest, limbs.l.foot), r: world(rest, limbs.r.foot) };
  const moved = rest.map((_, i) => i).filter((i) => idle.tracks.some((t) => t.name === `${rest[i]!.name}.quaternion`) || Object.values(trunk).includes(i) || SIDES.some((s) => Object.values(limbs[s]).includes(i)));
  const times: number[] = [];
  const turns = new Map(moved.map((i) => [i, [] as number[]]));
  const hipsPath: number[] = [];
  const last = new Map<number, Quaternion>();

  for (let k = 0; k <= KEYS; k++) {
    times.push((k / KEYS) * DANCE_S);
    const step = ROUTINES[name](((k % KEYS) / KEYS) * 4);
    const joints = rest.map((j) => ({ ...j, position: j.position.clone(), quaternion: j.quaternion.clone() }));

    const hips = joints[trunk.hips]!;
    const over = hips.parent >= 0 ? world(joints, hips.parent).quaternion.invert() : new Quaternion();
    hips.position.add(new Vector3(step.hips.x * height, step.hips.y * height, 0).applyQuaternion(over));
    turned(joints, trunk.hips, lean(step.hips));
    // The spine takes half of what the chest does, so the back bends rather than breaks.
    const half = { yaw: step.chest.yaw / 2, roll: step.chest.roll / 2, pitch: step.chest.pitch / 2 };
    turned(joints, trunk.spine, lean(half));
    turned(joints, trunk.chest, lean(half));
    turned(joints, trunk.head, lean(step.head));

    // The arms go with the chest: their directions are given as it faces.
    const facing = lean({ yaw: step.hips.yaw + step.chest.yaw, roll: step.hips.roll + step.chest.roll });
    for (const s of SIDES) {
      const l = limbs[s];
      const [upper, fore] = step.arms[s];
      aimed(joints, l.upperArm, l.forearm, new Vector3(...upper).applyQuaternion(facing));
      aimed(joints, l.forearm, l.hand, new Vector3(...fore).applyQuaternion(facing));

      const foot = feet[s];
      const goal = foot.position.clone().add(new Vector3(step.feet[s].out * sign(s) * height * 0.5, step.feet[s].up * height, 0));
      planted(joints, l, goal);
      // The foot as it stood, flat, turned out a little.
      const now = world(joints, l.foot).quaternion;
      const flat = lean({ yaw: step.feet[s].yaw * sign(s) }).multiply(foot.quaternion);
      turned(joints, l.foot, flat.multiply(now.invert()));
    }

    const p = joints[trunk.hips]!.position;
    hipsPath.push(p.x, p.y, p.z);
    for (const i of moved) {
      const q = joints[i]!.quaternion.normalize();
      // The nearer of a turn's two quaternions, so no key goes the long way round.
      const before = last.get(i);
      if (before && before.dot(q) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      last.set(i, q.clone());
      turns.get(i)!.push(q.x, q.y, q.z, q.w);
    }
  }

  const tracks = [
    new VectorKeyframeTrack(`${rest[trunk.hips]!.name}.position`, times, hipsPath),
    ...moved.map((i) => new QuaternionKeyframeTrack(`${rest[i]!.name}.quaternion`, times, turns.get(i)!)),
  ];
  return new AnimationClip(name, DANCE_S, tracks);
}

/** Bends a leg so its foot is at `goal`, or as near as it reaches, its knee the way it bends already. */
function planted(joints: Joint[], leg: { thigh: number; shin: number; foot: number }, goal: Vector3): void {
  const hip = world(joints, leg.thigh).position;
  const knee = world(joints, leg.shin).position;
  const ankle = world(joints, leg.foot).position;
  const a = knee.distanceTo(hip);
  const b = ankle.distanceTo(knee);
  const to = goal.clone().sub(hip);
  const reach = Math.min(to.length(), (a + b) * 0.999);
  if (reach < 1e-6) return;
  to.normalize();
  // The knee points forward of the line from hip to foot.
  const bend = Z.clone().addScaledVector(to, -Z.dot(to)).normalize();
  const along = Math.min(a, Math.max(-a, (a * a + reach * reach - b * b) / (2 * reach)));
  const off = Math.sqrt(Math.max(0, a * a - along * along));
  const kneeAt = hip.clone().addScaledVector(to, along).addScaledVector(bend, off);
  aimed(joints, leg.thigh, leg.shin, kneeAt.clone().sub(hip));
  aimed(joints, leg.shin, leg.foot, hip.clone().addScaledVector(to, reach).sub(kneeAt));
}
