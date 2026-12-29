import { AnimationClip, type Object3D, Quaternion, QuaternionKeyframeTrack, Vector3 } from 'three';

/**
 * Character-personality talk loops, generated procedurally from each biped's `idle` clip
 * (same approach as `dance.ts`): every biped shares the same upper-body bones (`spine`, `chest`,
 * `head`, `upper_arm_*`, `forearm_*`, `hand_*`), so all 64 characters get distinct talking
 * posture and gesture styles without re-exporting `.glb` files. Only upper-body bones are keyed,
 * so every loop layers cleanly over standing planted feet AND over `sit`.
 */
export const TALK_CLIPS = ['talk_deadpan', 'talk_grand', 'talk_nervous', 'talk_warm', 'talk_cool'] as const;
export type TalkClipName = (typeof TALK_CLIPS)[number];

/** Whether `name` is one of the procedural talk loops built here. */
export function isTalkClip(name: string): name is TalkClipName {
  return (TALK_CLIPS as readonly string[]).includes(name);
}

/** Loop duration in seconds per talk style, tuned to match each archetype's rhythm. */
export const TALK_DURATIONS: Record<TalkClipName, number> = {
  talk_deadpan: 2.6,
  talk_grand: 1.8,
  talk_nervous: 1.7,
  talk_warm: 2.2,
  talk_cool: 2.3,
};

/** Keys sampled across one closed loop; the last matches the first. */
const KEYS = 24;
const RAD = Math.PI / 180;

type Side = 'l' | 'r';
type Dir = readonly [number, number, number];
const SIDES = ['l', 'r'] as const;
const sign = (side: Side) => (side === 'l' ? 1 : -1);

interface TalkPose {
  chest: { yaw: number; roll: number; pitch: number };
  head: { yaw: number; roll: number; pitch: number };
  /** Target world-like model-local directions for [upperArm, forearm] on each side. */
  arms: Record<Side, [Dir, Dir]>;
}

const sin = (phase: number, cycles = 1, offset = 0) => Math.sin(2 * Math.PI * (phase * cycles - offset));
const cos = (phase: number, cycles = 1, offset = 0) => Math.cos(2 * Math.PI * (phase * cycles - offset));
const mix = (a: Dir, b: Dir, t: number): Dir => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
/** Mirrors a left-side direction (+X = left) onto `side`. */
const on = (side: Side, dir: Dir): Dir => [dir[0] * sign(side), dir[1], dir[2]];

const ROUTINES: Record<TalkClipName, (t: number) => TalkPose> = {
  // Dry, restrained local: arms low, minimal torso motion, one small understated right-hand flick.
  talk_deadpan: (t) => {
    const flick = Math.max(0, sin(t, 1, 0.15)) ** 2;
    const scan = sin(t, 1);
    const nod = Math.max(0, sin(t, 2, 0.35)) ** 2;
    return {
      chest: { yaw: 2.0 * scan, roll: 1.0 * scan, pitch: -2.5 },
      head: { yaw: 5.5 * scan, roll: 2.5 * cos(t, 1), pitch: -3 + 4.5 * nod },
      arms: {
        l: [on('l', [0.16, -0.97, 0.08]), on('l', [-0.06, -0.88, 0.46])],
        r: [
          on('r', mix([0.18, -0.96, 0.1], [0.22, -0.9, 0.32], flick)),
          on('r', mix([-0.06, -0.86, 0.5], [0.06, -0.62, 0.78], flick)),
        ],
      },
    };
  },

  // Theatrical / pompous / showbiz: puffed chest, chin high, wide sweeping two-handed flourishes.
  talk_grand: (t) => {
    const sweep = 0.5 + 0.5 * sin(t, 1);
    const beat = 0.5 + 0.5 * sin(t, 2, 0.1);
    const sway = sin(t, 1);
    return {
      chest: { yaw: 11 * sway, roll: -4 * sway, pitch: -6 - 3 * beat },
      head: { yaw: -6 * sway + 4 * sin(t, 2), roll: 4 * sway, pitch: -7 + 7 * beat },
      arms: {
        l: [
          on('l', mix([0.42, -0.78, 0.36], [0.82, 0.28, 0.5], 1 - sweep * 0.7)),
          on('l', mix([0.18, -0.35, 0.92], [0.58, 0.68, 0.45], beat)),
        ],
        r: [
          on('r', mix([0.42, -0.78, 0.38], [0.74, 0.48, 0.48], sweep)),
          on('r', mix([0.14, -0.32, 0.94], [0.46, 0.78, 0.42], 0.25 + 0.75 * beat)),
        ],
      },
    };
  },

  // Earnest / anxious / fidgety: leaning slightly in, quick small close-to-chest hand beats, eager tilts.
  talk_nervous: (t) => {
    const quick = 0.5 + 0.5 * sin(t, 2);
    const alt = 0.5 + 0.5 * sin(t, 2, 0.25);
    const fidget = sin(t, 1);
    return {
      chest: { yaw: 5 * fidget, roll: 3 * sin(t, 2), pitch: 6 + 2 * quick },
      head: { yaw: 9 * sin(t, 1, 0.1), roll: 7 * cos(t, 2), pitch: -2 + 6 * alt },
      arms: {
        l: [
          on('l', mix([0.22, -0.84, 0.48], [0.28, -0.66, 0.68], alt)),
          on('l', mix([-0.34, 0.18, 0.92], [-0.28, 0.52, 0.8], alt)),
        ],
        r: [
          on('r', mix([0.24, -0.82, 0.5], [0.3, -0.62, 0.7], quick)),
          on('r', mix([-0.32, 0.22, 0.92], [-0.24, 0.56, 0.78], quick)),
        ],
      },
    };
  },

  // Friendly / gossipy / welcoming: warm forward lean, open-palm alternating beats, gentle nods.
  talk_warm: (t) => {
    const rightLead = 0.5 + 0.5 * sin(t, 1);
    const leftLead = 0.5 - 0.5 * sin(t, 1);
    const nod = 0.5 + 0.5 * sin(t, 2, 0.2);
    return {
      chest: { yaw: 6 * sin(t, 1), roll: 3.5 * cos(t, 1), pitch: 4.5 + 2 * nod },
      head: { yaw: 6 * sin(t, 1, 0.15), roll: 4.5 * sin(t, 1), pitch: -2 + 7 * nod },
      arms: {
        l: [
          on('l', mix([0.28, -0.84, 0.44], [0.46, -0.58, 0.66], leftLead)),
          on('l', mix([0.04, -0.18, 0.98], [0.3, 0.26, 0.92], leftLead)),
        ],
        r: [
          on('r', mix([0.28, -0.84, 0.44], [0.48, -0.54, 0.68], rightLead)),
          on('r', mix([0.06, -0.14, 0.98], [0.32, 0.3, 0.9], rightLead)),
        ],
      },
    };
  },

  // Laid-back / rock-and-roll / aloof: relaxed lean back, loose left arm, smooth right-hand groove beats.
  talk_cool: (t) => {
    const groove = 0.5 + 0.5 * sin(t, 2);
    const sway = sin(t, 1);
    return {
      chest: { yaw: -6 + 4.5 * sway, roll: -3.5 * sway, pitch: -4.5 },
      head: { yaw: 7 + 5 * sway, roll: -4 * cos(t, 1), pitch: -5.5 + 6 * groove },
      arms: {
        l: [on('l', [0.22, -0.95, 0.08]), on('l', [0.06, -0.88, 0.46])],
        r: [
          on('r', mix([0.34, -0.8, 0.48], [0.48, -0.62, 0.62], groove)),
          on('r', mix([0.08, -0.26, 0.96], [0.26, 0.22, 0.94], groove)),
        ],
      },
    };
  },
};

interface Joint {
  name: string;
  parent: number;
  position: Vector3;
  quaternion: Quaternion;
}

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

function world(joints: readonly Joint[], index: number): { position: Vector3; quaternion: Quaternion } {
  const position = new Vector3();
  const quaternion = new Quaternion();
  for (let i = index; i >= 0; i = joints[i]!.parent) {
    position.applyQuaternion(joints[i]!.quaternion).add(joints[i]!.position);
    quaternion.premultiply(joints[i]!.quaternion);
  }
  return { position, quaternion };
}

function turned(joints: Joint[], index: number, turn: Quaternion): void {
  const joint = joints[index]!;
  const parent = joint.parent >= 0 ? world(joints, joint.parent).quaternion : new Quaternion();
  joint.quaternion.premultiply(parent.clone().invert().multiply(turn).multiply(parent));
}

function aimed(joints: Joint[], index: number, child: number, dir: Vector3): void {
  const from = world(joints, child).position.sub(world(joints, index).position);
  if (from.lengthSq() < 1e-10 || dir.lengthSq() < 1e-10) return;
  turned(joints, index, new Quaternion().setFromUnitVectors(from.normalize(), dir.clone().normalize()));
}

const X = new Vector3(1, 0, 0);
const Y = new Vector3(0, 1, 0);
const Z = new Vector3(0, 0, 1);

function lean({ yaw = 0, roll = 0, pitch = 0 }: { yaw?: number; roll?: number; pitch?: number }): Quaternion {
  return new Quaternion()
    .setFromAxisAngle(Y, yaw * RAD)
    .multiply(new Quaternion().setFromAxisAngle(Z, -roll * RAD))
    .multiply(new Quaternion().setFromAxisAngle(X, pitch * RAD));
}

/** Generated talk clips, cached per `idle` clip and shared across copies of a model. */
const made = new WeakMap<AnimationClip, Map<TalkClipName, AnimationClip | null>>();

/** The model's procedural upper-body talk loop `name`, built on first use; null if not a biped or missing `idle`. */
export function talkClip(object: Object3D, name: TalkClipName): AnimationClip | null {
  const idle = AnimationClip.findByName(object.animations, 'idle');
  if (!idle) return null;
  let clips = made.get(idle);
  if (!clips) made.set(idle, (clips = new Map()));
  let clip = clips.get(name);
  if (clip === undefined) clips.set(name, (clip = buildTalkClip(object, idle, name)));
  return clip;
}

function buildTalkClip(object: Object3D, idle: AnimationClip, name: TalkClipName): AnimationClip | null {
  const rest = standing(object, idle);
  const find = (bone: string) => rest.findIndex((j) => j.name === bone);
  const trunk = { spine: find('spine'), chest: find('chest'), head: find('head') };
  const arm = (s: Side) => ({
    upperArm: find(`upper_arm_${s}`),
    forearm: find(`forearm_${s}`),
    hand: find(`hand_${s}`),
  });
  const arms = { l: arm('l'), r: arm('r') };
  if ([...Object.values(trunk), ...Object.values(arms.l), ...Object.values(arms.r)].some((i) => i < 0)) return null;

  const duration = TALK_DURATIONS[name];
  const moved = [
    trunk.spine,
    trunk.chest,
    trunk.head,
    arms.l.upperArm,
    arms.l.forearm,
    arms.r.upperArm,
    arms.r.forearm,
  ];
  const times: number[] = [];
  const turns = new Map(moved.map((i) => [i, [] as number[]]));
  const last = new Map<number, Quaternion>();

  for (let k = 0; k <= KEYS; k++) {
    const phase = (k % KEYS) / KEYS;
    times.push((k / KEYS) * duration);
    const pose = ROUTINES[name](phase);
    const joints = rest.map((j) => ({ ...j, position: j.position.clone(), quaternion: j.quaternion.clone() }));

    const half = { yaw: pose.chest.yaw / 2, roll: pose.chest.roll / 2, pitch: pose.chest.pitch / 2 };
    turned(joints, trunk.spine, lean(half));
    turned(joints, trunk.chest, lean(half));
    turned(joints, trunk.head, lean(pose.head));

    const facing = lean({ yaw: pose.chest.yaw, roll: pose.chest.roll });
    for (const s of SIDES) {
      const a = arms[s];
      const [upper, fore] = pose.arms[s];
      aimed(joints, a.upperArm, a.forearm, new Vector3(...upper).applyQuaternion(facing));
      aimed(joints, a.forearm, a.hand, new Vector3(...fore).applyQuaternion(facing));
    }

    for (const i of moved) {
      const q = joints[i]!.quaternion.normalize();
      const before = last.get(i);
      if (before && before.dot(q) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      last.set(i, q.clone());
      turns.get(i)!.push(q.x, q.y, q.z, q.w);
    }
  }

  const tracks = moved.map((i) => new QuaternionKeyframeTrack(`${rest[i]!.name}.quaternion`, times, turns.get(i)!));
  return new AnimationClip(name, duration, tracks);
}
