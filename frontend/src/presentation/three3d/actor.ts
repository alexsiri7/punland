import { type AnimationAction, AnimationClip, AnimationMixer, Box3, LoopOnce, Matrix4, type Object3D, PropertyBinding, Quaternion, Vector3 } from 'three';
import type { AnimationName } from '../renderer';
import { danceClip, isDance } from './dance';
import { isTalkClip, talkClip } from './talk';

/** Clips whose legs intentionally leave their standing rest spots (walking, sitting, lying, turning, tiptoeing). */
const UNPLANTED_CLIPS: ReadonlySet<string> = new Set([
  'walk',
  'run',
  'carry_tray',
  'sit',
  'sit_down',
  'stand_up',
  'lie',
  'turn_l',
  'turn_r',
  'reach_high',
]);
/** Clips where at least one foot must touch the floor on every frame. */
const WALK_GROUNDED_CLIPS: ReadonlySet<string> = new Set(['walk', 'carry_tray']);
/** Seconds foot-planting IK takes to blend in when returning from a walk/sit to a standing pose. */
const PLANT_BLEND_S = 0.18;
/** Model-local forward axis (+Z, per ARCHITECTURE.md §8) used as the knee bend pole. */
const LOCAL_FORWARD = new Vector3(0, 0, 1);

interface LegChain {
  thigh: Object3D;
  shin: Object3D;
  foot: Object3D;
  upperLen: number;
  lowerLen: number;
  restFootPos: Vector3;
  restFootQuat: Quaternion;
}

interface LegRig {
  hips: Object3D;
  left: LegChain;
  right: LegChain;
  restFootY: number;
  runFloorCap: number;
}

const _invRoot = new Matrix4();
const _invRootQuat = new Quaternion();
const _rootQuat = new Quaternion();
const _vA = new Vector3();
const _vB = new Vector3();
const _vC = new Vector3();
const _vTo = new Vector3();
const _vBend = new Vector3();
const _vKnee = new Vector3();
const _vCurDir = new Vector3();
const _vWantDir = new Vector3();
const _qParent = new Quaternion();
const _qInvParent = new Quaternion();
const _qDelta = new Quaternion();
const _qTarget = new Quaternion();
const _qCur = new Quaternion();

function localPos(node: Object3D, invRoot: Matrix4, out: Vector3): Vector3 {
  return node.getWorldPosition(out).applyMatrix4(invRoot);
}

function localQuat(node: Object3D, invRootQuat: Quaternion, out: Quaternion): Quaternion {
  return node.getWorldQuaternion(out).premultiply(invRootQuat);
}

function measureLeg(object: Object3D, side: 'l' | 'r', invRoot: Matrix4, invRootQuat: Quaternion): LegChain | null {
  const thigh = object.getObjectByName(`thigh_${side}`);
  const shin = object.getObjectByName(`shin_${side}`);
  const foot = object.getObjectByName(`foot_${side}`);
  if (!thigh || !shin || !foot) return null;
  const hipP = localPos(thigh, invRoot, new Vector3());
  const kneeP = localPos(shin, invRoot, new Vector3());
  const ankleP = localPos(foot, invRoot, new Vector3());
  const upperLen = hipP.distanceTo(kneeP);
  const lowerLen = kneeP.distanceTo(ankleP);
  if (upperLen < 1e-4 || lowerLen < 1e-4) return null;
  return {
    thigh,
    shin,
    foot,
    upperLen,
    lowerLen,
    restFootPos: ankleP,
    restFootQuat: localQuat(foot, invRootQuat, new Quaternion()),
  };
}

function measureLegRig(object: Object3D, hipHeight: number): LegRig | null {
  const hips = object.getObjectByName('hips');
  if (!hips) return null;
  object.updateMatrixWorld(true);
  _invRoot.copy(object.matrixWorld).invert();
  object.getWorldQuaternion(_invRootQuat).invert();
  const left = measureLeg(object, 'l', _invRoot, _invRootQuat);
  const right = measureLeg(object, 'r', _invRoot, _invRootQuat);
  if (!left || !right) return null;
  return {
    hips,
    left,
    right,
    restFootY: Math.min(left.restFootPos.y, right.restFootPos.y),
    runFloorCap: 0.012 * Math.max(0.4, hipHeight / 0.62),
  };
}

/** Shifts `hips` vertically by `deltaY` in model-local space, independent of root rotation/scale. */
function shiftHipsY(object: Object3D, hips: Object3D, deltaY: number): void {
  if (Math.abs(deltaY) < 1e-5 || !hips.parent) return;
  _invRoot.copy(object.matrixWorld).invert();
  localPos(hips, _invRoot, _vA);
  _vA.y += deltaY;
  _vA.applyMatrix4(object.matrixWorld);
  hips.parent.worldToLocal(_vA);
  hips.position.copy(_vA);
  hips.updateMatrixWorld(true);
}

/** Rotates `bone` so its child direction matches `wantDirLocal` (model-local), blended by `weight`. */
function aimBone(bone: Object3D, child: Object3D, wantDirLocal: Vector3, weight: number): void {
  if (!bone.parent) return;
  localPos(bone, _invRoot, _vA);
  localPos(child, _invRoot, _vB);
  _vCurDir.subVectors(_vB, _vA);
  if (_vCurDir.lengthSq() < 1e-10 || wantDirLocal.lengthSq() < 1e-10) return;
  _vCurDir.normalize();
  _vWantDir.copy(wantDirLocal).normalize();
  // Convert model-local direction delta into world space, then into bone's parent local space.
  _vCurDir.applyQuaternion(_rootQuat);
  _vWantDir.applyQuaternion(_rootQuat);
  _qDelta.setFromUnitVectors(_vCurDir, _vWantDir);
  bone.parent.getWorldQuaternion(_qParent);
  _qInvParent.copy(_qParent).invert();
  _qTarget.copy(_qInvParent).multiply(_qDelta).multiply(_qParent).multiply(bone.quaternion).normalize();
  if (weight >= 0.999) bone.quaternion.copy(_qTarget);
  else bone.quaternion.slerp(_qTarget, weight);
  bone.updateMatrixWorld(true);
}

/** Two-bone analytical leg IK keeping `leg.foot` planted at `leg.restFootPos` and flat at `leg.restFootQuat`. */
function solveLegIk(leg: LegChain, weight: number): void {
  localPos(leg.thigh, _invRoot, _vA);
  _vTo.subVectors(leg.restFootPos, _vA);
  const a = leg.upperLen;
  const b = leg.lowerLen;
  const maxReach = (a + b) * 0.998;
  const minReach = Math.abs(a - b) + 1e-4;
  const reach = Math.min(maxReach, Math.max(minReach, _vTo.length()));
  if (reach < 1e-5) return;
  _vTo.normalize();
  // Knee bends forward (+Z in model-local space), perpendicular to the hip-to-foot line.
  _vBend.copy(LOCAL_FORWARD).addScaledVector(_vTo, -LOCAL_FORWARD.dot(_vTo));
  if (_vBend.lengthSq() < 1e-6) _vBend.set(0, 0, 1);
  else _vBend.normalize();
  const along = Math.min(a, Math.max(-a, (a * a + reach * reach - b * b) / (2 * reach)));
  const off = Math.sqrt(Math.max(0, a * a - along * along));
  _vKnee.copy(_vA).addScaledVector(_vTo, along).addScaledVector(_vBend, off);
  _vC.copy(_vA).addScaledVector(_vTo, reach);

  // 1. Aim thigh toward knee.
  aimBone(leg.thigh, leg.shin, _vWantDir.subVectors(_vKnee, _vA), weight);
  // 2. Aim shin toward foot target.
  localPos(leg.shin, _invRoot, _vB);
  aimBone(leg.shin, leg.foot, _vWantDir.subVectors(_vC, _vB), weight);
  // 3. Keep foot sole flat on the floor (matching standing rest orientation).
  if (leg.foot.parent) {
    leg.foot.parent.getWorldQuaternion(_qParent);
    _qInvParent.copy(_qParent).invert();
    _qTarget.copy(_qInvParent).multiply(_rootQuat).multiply(leg.restFootQuat).normalize();
    if (weight >= 0.999) leg.foot.quaternion.copy(_qTarget);
    else {
      _qCur.copy(leg.foot.quaternion);
      leg.foot.quaternion.copy(_qCur).slerp(_qTarget, weight);
    }
    leg.foot.updateMatrixWorld(true);
  }
}

/** Seconds one clip takes to cross-fade into the next. */
const FADE_S = 0.2;
/** Seconds a once-clip takes to fade back into the loop after it, and walking into or out of idle (#496). */
const FADE_BACK_S = 0.3;
const FADE_WALK_S = 0.25;
/** The bone the upper body hangs from (art/blender/lib/rig.py): it and all under it are the upper layer, the rest (root, hips, legs, tail) the base. */
const UPPER_ROOT = 'spine';
/** Rests whose upper half plays over the base clip `idle` (an instrument's stage loop that is all arms), #496. */
const UPPER_RESTS: ReadonlySet<string> = new Set<AnimationName>(['strum', 'keys']);
/** Rests the character stays in while it talks, talking with its upper half (#496). */
const SEATED: ReadonlySet<string> = new Set<AnimationName>(['sit']);
/** Seated upper-body rest loops played over `sit` (#598). */
const SEATED_RESTS: ReadonlySet<string> = new Set<AnimationName>(['eat', 'drink', 'chat', 'laugh']);
/** What a seated character plays with its upper body alone: its talk, eat, drink and social loops. */
const SEATED_TALK: ReadonlySet<string> = new Set<AnimationName>([
  'talk',
  'talk_b',
  'talk_c',
  'talk_deadpan',
  'talk_grand',
  'talk_nervous',
  'talk_warm',
  'talk_cool',
  'listen',
  'eat',
  'drink',
  'laugh',
  'chat',
]);
/** How much faster `walk` plays for a model with no `run` clip. */
const RUN_PACE = 1.8;
/**
 * The ground speed a biped's `walk` and `run` keep their feet to at their own rate, in metres a
 * second per metre of hip height (art/blender/lib/clips.py: the walk's stride of thigh -28° to
 * +24° twice in 0.83 s is about 2.1 hip heights a second, the run's about 4.9), for a model whose
 * clips don't say (glTF `extras.speed`, #497).
 */
const STRIDE = { walk: 2.1, run: 4.9 } as const;
/** Without a `hips` bone: the walk's speed for a model of the protagonist's 1.5 m is about 1.3 m/s. */
const WALK_PER_HEIGHT = 1.3 / 1.5;
/** The slowest and fastest a walk or run is played, against its own rate: a measured pace off the scale is a jump, not a walk. */
const RATE = { min: 0.3, max: 2.5 } as const;

/** The asset contract's clips that play once; the rest loop. */
const ONCE: ReadonlySet<string> = new Set<AnimationName>([
  'pickup',
  'use',
  'sit_down',
  'stand_up',
  // An interaction's (#500): a look, a reach, a hand-over, a knock, a door, a point.
  'look',
  'reach_mid',
  'reach_high',
  'give',
  'take',
  'knock',
  'open_door',
  'point',
]);
/** Seconds sitting down or standing up takes for a model without the clip: a slow cross-fade instead. */
const FADE_SEAT_S = 0.45;
/** The blend from lying into `stand_up` as it gets up (s). */
const FADE_UP_S = 0.6;

/** A clip's tracks split in two by the bones they move: the upper body's (`upper`) and the rest (`lower`). */
export interface SplitClip {
  lower: AnimationClip;
  upper: AnimationClip;
}

/** The names of the upper body's bones: `spine` and every node under it; null for a model without one. */
export function upperBones(object: Object3D): ReadonlySet<string> | null {
  const spine = object.getObjectByName(UPPER_ROOT);
  if (!spine) return null;
  const names = new Set<string>();
  spine.traverse((node) => {
    if (node.name) names.add(node.name);
  });
  return names;
}

/** The clip split in two layers by the bones its tracks move (#496): every track is in exactly one. */
export function splitClip(clip: AnimationClip, upper: ReadonlySet<string>): SplitClip {
  const isUpper = (name: string) => upper.has(PropertyBinding.parseTrackName(name).nodeName);
  const part = (side: string, keep: boolean) => {
    const out = new AnimationClip(`${clip.name}:${side}`, clip.duration, clip.tracks.filter((track) => isUpper(track.name) === keep));
    out.userData = clip.userData;
    return out;
  };
  return { lower: part('lower', false), upper: part('upper', true) };
}

/** Split clips, built once per clip and bone set and shared by the actors of a model. */
const splits = new WeakMap<AnimationClip, Map<ReadonlySet<string>, SplitClip>>();

/** One layer of an actor's body, playing one action at a time and cross-fading to the next. */
class Layer {
  current: AnimationAction | null = null;
  /** Fades to `action` over `fadeS`; true if it changed. `syncTo`: an action whose time it starts at, so the two halves of one clip keep step. */
  to(action: AnimationAction, fadeS: number, syncTo?: AnimationAction | null): boolean {
    if (action === this.current) return false;
    action.reset();
    if (syncTo && syncTo.getClip().duration === action.getClip().duration) action.time = syncTo.time;
    action.play();
    if (this.current) action.crossFadeFrom(this.current, fadeS, false);
    this.current = action;
    return true;
  }
}

/**
 * A placed model playing its clips (asset contract), with an AnimationMixer of its own. A biped's
 * body plays in two layers (#496): the base (hips and legs) and the upper body (`spine` up), each
 * the matching half of a clip, so a seated character can talk without standing, or a walker carry
 * something without swinging its arms through it. Without a `spine` the whole body is one layer.
 */
export class Actor {
  private readonly mixer: AnimationMixer;
  /** The base layer (the whole body for a model with no `spine`). */
  private readonly base = new Layer();
  /** The upper layer; null for a model with no `spine`. */
  private readonly top: Layer | null;
  private readonly upperNames: ReadonlySet<string> | null;
  /** The base clip playing now, by name, and the clip its upper half plays (the base's own unless something else is asked for). */
  private baseClip: AnimationClip | null = null;
  private upperClip: AnimationClip | null = null;
  /** What the upper half plays over the base instead of its own (`playUpper`), and a once-gesture playing over it. */
  private upperAsked: AnimationName | null = null;
  private gesturing: AnimationClip | null = null;
  /** Whether it holds something (`hold`): standing or walking, its upper half carries it with arms up. */
  private holding = false;
  /** Whether the held item is a serving tray (`object/tray`), preferring `carry_tray` over `carry`. */
  private holdingTray = false;
  /** How fast it goes over the ground now, in m/s; null while it isn't being moved (walk and run play at their own rate). */
  private pace: number | null = null;
  /** Its hip height in metres, its walk's stride, measured as it is built (0 if it has no `hips` bone). */
  private readonly hips: number;
  /** Lowest foot bone height above root in standing rest pose, in metres (null without `foot_l`/`foot_r`). */
  private readonly restFootY: number | null;
  /** Standing leg rig for runtime foot-planting IK and walk floor grounding (null without full leg bones). */
  private readonly legRig: LegRig | null;
  /** Blend weight (0..1) for standing foot-planting IK so transitions out of walk/sit don't pop. */
  private plantWeight = 1;
  /** Its height in metres, as it is built. */
  private readonly height: number;

  /**
   * `rest`: the clip it plays for `idle` when its model has it, such as `sit` for a seated
   * placement. `phaseS`: optional starting offset in seconds so characters in the same room
   * breathe naturally out of phase rather than in lockstep.
   */
  constructor(
    readonly object: Object3D,
    private rest?: AnimationName,
    phaseS = 0,
  ) {
    this.mixer = new AnimationMixer(object);
    object.updateMatrixWorld(true);
    const base = object.getWorldPosition(new Vector3()).y;
    const hips = object.getObjectByName('hips');
    this.hips = hips ? Math.max(0, hips.getWorldPosition(new Vector3()).y - base) : 0;
    const footL = object.getObjectByName('foot_l');
    const footR = object.getObjectByName('foot_r');
    this.restFootY =
      footL && footR
        ? Math.min(footL.getWorldPosition(new Vector3()).y, footR.getWorldPosition(new Vector3()).y) - base
        : null;
    this.legRig = measureLegRig(object, this.hips);
    const box = new Box3().setFromObject(object);
    this.height = box.isEmpty() ? 0 : box.max.y - box.min.y;
    this.upperNames = upperBones(object);
    this.top = this.upperNames ? new Layer() : null;
    this.mixer.addEventListener('finished', (event) => {
      const clip = (event as unknown as { action: AnimationAction }).action.getClip();
      if (this.gesturing && clip === this.split(this.gesturing)?.upper) {
        this.gesturing = null;
        this.layUpper(FADE_BACK_S);
      }
      // Sat down or stood up: on to what was asked for meanwhile, else its rest.
      const moving = this.moving;
      if (moving && (clip === moving || clip === this.split(moving)?.lower)) {
        this.moving = null;
        const next = this.afterMoving ?? 'idle';
        this.afterMoving = null;
        this.play(next);
      }
    });
    this.play('idle');
    if (phaseS > 0 && this.base.current) this.mixer.update(phaseS);
    this.applyGrounding(0);
  }

  /** Sitting down or standing up now (`sit_down`, `stand_up`): what it is asked to play meanwhile waits until it is done. */
  private moving: AnimationClip | null = null;
  private afterMoving: AnimationName | null = null;

  /**
   * Sits down (rests in `sit` from now on, `sit_down` first when the model has it) or stands up
   * (`stand_up` first, then stands idle); what it is asked to play meanwhile plays once it is done.
   * Returns how long that takes, in ms (0 without the clip).
   */
  sit(seated: boolean, lying = false): number {
    const resting = this.rest !== undefined && (this.rest === 'lie' || SEATED.has(this.rest) || SEATED_RESTS.has(this.rest));
    if (seated && lying) {
      // Lying (schema 1.63): put down at once, in `lie` (`sit` without it), with no way down to it.
      this.rest = 'lie';
      this.moving = null;
      this.afterMoving = null;
      this.playWith('idle', 0);
      return 0;
    }
    if (seated === resting && this.rest !== 'lie') return 0;
    const wasLying = this.rest === 'lie';
    this.rest = seated ? 'sit' : undefined;
    // Up from lying (schema 1.96, waking in bed): rolled up into `stand_up` over a slow blend, so it
    // is seen getting up; lying down to sit stays a cut.
    const clip = wasLying && seated ? null : this.find(seated ? 'sit_down' : 'stand_up');
    if (!clip) {
      this.moving = null;
      this.afterMoving = null;
      this.playWith('idle', FADE_SEAT_S);
      return 0;
    }
    this.moving = null;
    this.playWith(clip.name as AnimationName, wasLying ? FADE_UP_S : FADE_S);
    this.moving = clip;
    this.afterMoving = null;
    return clip.duration * 1000;
  }

  /**
   * How high a seat its `sit` clip sits it on, in metres above its feet: its hips' height in the
   * clip's first frame, less a tenth of their standing height (the thighs' thickness under them,
   * art/blender/lib/clips.py `sit_clip`: about 0.46 m for the protagonist). Null for a model with
   * no `sit` or no `hips`. Measured once, leaving its pose as it was.
   */
  seatHeight(): number | null {
    if (this.seatAt !== undefined) return this.seatAt;
    const sit = this.find('sit');
    const hips = this.object.getObjectByName('hips');
    if (!sit || !hips || this.hips <= 0) {
      this.sitLift = 0;
      return (this.seatAt = null);
    }
    const kept: [Object3D, Vector3, Quaternion, Vector3][] = [];
    // Its bones only: copying the model's own quaternion back would turn its rotation into an
    // equal one with x and z of a half turn, and the next turn (rotation.y alone) would face it
    // the other way round (it sat with its back to the room).
    this.object.traverse((node) => {
      if (node !== this.object) kept.push([node, node.position.clone(), node.quaternion.clone(), node.scale.clone()]);
    });
    const mixer = new AnimationMixer(this.object);
    mixer.clipAction(sit).play();
    mixer.update(0);
    this.object.updateMatrixWorld(true);
    const base = this.object.getWorldPosition(new Vector3()).y;
    const sitting = hips.getWorldPosition(new Vector3()).y - base;
    const footL = this.object.getObjectByName('foot_l');
    const footR = this.object.getObjectByName('foot_r');
    if (this.restFootY !== null && footL && footR) {
      const sitFoot = Math.min(footL.getWorldPosition(new Vector3()).y, footR.getWorldPosition(new Vector3()).y) - base;
      this.sitLift = Math.max(0, sitFoot - this.restFootY);
    } else {
      this.sitLift = 0;
    }
    mixer.stopAllAction();
    mixer.uncacheRoot(this.object);
    for (const [node, position, quaternion, scale] of kept) {
      node.position.copy(position);
      node.quaternion.copy(quaternion);
      node.scale.copy(scale);
    }
    this.object.updateMatrixWorld(true);
    return (this.seatAt = sitting - 0.1 * this.hips);
  }

  /**
   * How far the `sit` clip lifts the character's feet above their standing rest height, in metres:
   * tall bipeds whose bent knees raise their feet off the floor can be lowered by up to this much
   * onto a low bench or sofa without sinking their shoes through the floor.
   */
  sitFootLift(): number {
    if (this.sitLift === undefined) this.seatHeight();
    return this.sitLift ?? 0;
  }

  private seatAt: number | null | undefined;
  private sitLift: number | undefined;

  /** Finishes sitting down or standing up at once (a room drawn with it seated): it plays what comes after. */
  settle(): void {
    if (!this.moving) return;
    this.moving = null;
    const next = this.afterMoving ?? 'idle';
    this.afterMoving = null;
    this.playWith(next, 0);
  }

  /** Whether it is sitting down or standing up now. */
  get seating(): boolean {
    return this.moving !== null;
  }

  private find(name: string): AnimationClip | null {
    return (
      AnimationClip.findByName(this.object.animations, name) ??
      (isDance(name) ? danceClip(this.object, name) : null) ??
      (isTalkClip(name) ? talkClip(this.object, name) : null)
    );
  }

  /** The clip's two halves for this model's bones; null for a model played whole. */
  private split(clip: AnimationClip): SplitClip | null {
    const upper = this.upperNames;
    if (!upper) return null;
    let byBones = splits.get(clip);
    if (!byBones) splits.set(clip, (byBones = new Map()));
    // Models of one kind share a clip but not their bone set objects: key by the names.
    const key = [...byBones.keys()].find((names) => names.size === upper.size && [...names].every((n) => upper.has(n))) ?? upper;
    let split = byBones.get(key);
    if (!split) byBones.set(key, (split = splitClip(clip, upper)));
    return split;
  }

  /** The action of a clip (or its half) on this model, set to play once for a once-clip. */
  private action(clip: AnimationClip, of: AnimationClip): AnimationAction {
    const action = this.mixer.clipAction(clip);
    if (ONCE.has(of.name)) {
      action.setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
    }
    return action;
  }

  /** How long the fade from the clip playing now to `next` takes. */
  private fade(next: AnimationClip): number {
    const was = this.baseClip?.name;
    if (was && ONCE.has(was)) return FADE_BACK_S;
    const moving = (name: string | undefined) => name === 'walk' || name === 'run';
    if (moving(was) !== moving(next.name)) return FADE_WALK_S;
    return FADE_S;
  }

  /** The clip the upper half plays now: a gesture, else what was asked for, else carrying while standing or walking holding something, else the base's own. */
  private upperFor(base: AnimationClip): AnimationClip {
    if (this.gesturing) return this.gesturing;
    const asked = this.upperAsked ? this.find(this.upperAsked) : null;
    if (asked) return asked;
    if (this.holding && (base.name === 'idle' || base.name === 'walk' || base.name === 'run')) {
      return (this.holdingTray ? this.find('carry_tray') : null) ?? this.find('carry') ?? this.find('idle') ?? base;
    }
    return base;
  }

  /** Lays the upper half for the base clip playing now. */
  private layUpper(fadeS: number): void {
    const base = this.baseClip;
    if (!this.top || !base) return;
    const clip = this.upperFor(base);
    const half = this.split(clip);
    if (!half) return;
    const action = this.action(half.upper, clip);
    action.timeScale = clip === base ? (this.base.current?.timeScale ?? 1) : 1;
    // The base's own upper half keeps step with its legs.
    this.top.to(action, fadeS, clip === base ? this.base.current : null);
    this.upperClip = clip;
  }

  /**
   * Cross-fades to the clip, or to `idle` when the model lacks it (only `idle` and `walk` are
   * required); a model with neither stays as it is. Its rest plays for `idle`; a seated rest stays
   * while it talks, the talk in its upper half (#496), and a rest that is all arms (`strum`, `keys`)
   * plays over a standing `idle`.
   */
  play(name: AnimationName): void {
    // Sitting down or standing up, it finishes first.
    if (this.moving) {
      this.afterMoving = name;
      return;
    }
    this.playWith(name);
  }

  private playWith(name: AnimationName, fade?: number): void {
    // Lying, it lies whatever it is asked to play, but a walk (which gets it up).
    if (this.rest === 'lie' && name !== 'walk' && name !== 'run') name = this.find('lie') ? 'lie' : 'sit';
    let upper: AnimationName | null = null;
    if (name === 'idle' && this.rest) {
      if (this.top && SEATED_RESTS.has(this.rest) && this.find('sit') && this.find(this.rest)) {
        upper = this.rest;
        name = 'sit';
      } else if (this.find(this.rest)) {
        name = this.rest;
      } else if (SEATED_RESTS.has(this.rest) && this.find('sit')) {
        name = 'sit';
      }
    }
    if (this.top && UPPER_RESTS.has(name) && this.find(name) && this.find('idle')) {
      upper = name;
      name = 'idle';
    }
    // Seated, it talks, listens, eats, drinks, chats or laughs with its upper body over its seat (#496, #499, #598).
    const seatedBase: AnimationName | undefined = this.rest && SEATED_RESTS.has(this.rest) ? 'sit' : this.rest;
    if (this.top && SEATED_TALK.has(name) && seatedBase && SEATED.has(seatedBase) && this.find(seatedBase) && this.find(name)) {
      upper = name;
      name = seatedBase;
    }
    const clip =
      this.find(name) ??
      (name === 'run' ? this.find('walk') : null) ??
      (seatedBase && SEATED.has(seatedBase) && SEATED_TALK.has(name) ? this.find(seatedBase) : null) ??
      this.find('idle');
    if (!clip) return;
    const fadeS = fade ?? this.fade(clip);
    const half = this.split(clip);
    const action = this.action(half ? half.lower : clip, clip);
    action.timeScale = this.rate(clip, name);
    this.baseClip = clip;
    // A room's dancers keep the beat together, whenever each one started.
    if (this.base.to(action, fadeS) && isDance(clip.name)) action.time = this.clockS % clip.duration;
    this.upperAsked = upper;
    this.layUpper(fadeS);
  }

  /** Plays `name` over the upper half of whatever the base plays (null: the base's own again), #496. */
  playUpper(name: AnimationName | null): void {
    this.upperAsked = name;
    this.layUpper(FADE_S);
  }

  /** Plays `name` once with the upper half, then goes back to what it played (#496). */
  gesture(name: AnimationName): void {
    const clip = this.find(name);
    if (!clip || !this.top) return;
    this.gesturing = clip;
    const half = this.split(clip);
    if (!half) return;
    const action = this.mixer.clipAction(half.upper);
    action.setLoop(LoopOnce, 1);
    action.clampWhenFinished = false;
    this.top.to(action, FADE_S);
    this.upperClip = clip;
  }

  /** Whether it holds something (a `hold`): standing or walking, its upper half carries it (`carry_tray` for a tray, else `carry`, else `idle`) with arms up rather than hanging or swinging. */
  hold(holding: boolean, tray = false): void {
    const nextTray = holding && tray;
    if (holding === this.holding && nextTray === this.holdingTray) return;
    this.holding = holding;
    this.holdingTray = nextTray;
    this.layUpper(FADE_S);
  }

  /**
   * The ground speed, in m/s, its `walk` or `run` clip keeps its feet to at its own rate: the clip's
   * `extras.speed` (glTF, A1 #497), or else from its hip height, or its height. Null for any other
   * clip, or a model it can't tell for.
   */
  clipSpeed(name: 'walk' | 'run'): number | null {
    const clip = AnimationClip.findByName(this.object.animations, name);
    if (!clip) return null;
    const speed = (clip.userData as { speed?: unknown } | undefined)?.speed;
    if (typeof speed === 'number' && Number.isFinite(speed) && speed > 0) return speed;
    if (this.hips > 0) return STRIDE[name] * this.hips;
    if (this.height > 0) return name === 'walk' ? WALK_PER_HEIGHT * this.height : WALK_PER_HEIGHT * this.height * (STRIDE.run / STRIDE.walk);
    return null;
  }

  /**
   * How fast it goes over the ground, in m/s (#492): its `walk` or `run` plays at pace / the clip's
   * own speed, so its feet keep to the floor. Null plays them at their own rate.
   */
  setPace(mps: number | null): void {
    this.pace = mps !== null && Number.isFinite(mps) && mps >= 0 ? mps : null;
    const current = this.base.current;
    const clip = this.baseClip;
    if (!current || !clip) return;
    if (clip.name === 'walk' || clip.name === 'run') {
      current.timeScale = this.rate(clip, this.running ? 'run' : clip.name);
      if (this.upperClip === clip && this.top?.current) this.top.current.timeScale = current.timeScale;
    }
  }

  /** Whether `run` was asked for and is played as a fast walk. */
  private running = false;

  /** The rate a clip plays at, asked for as `name`. */
  private rate(clip: AnimationClip, name: AnimationName): number {
    if (clip.name !== 'walk' && clip.name !== 'run') return 1;
    this.running = name === 'run' && clip.name === 'walk';
    const own = this.clipSpeed(clip.name);
    if (this.pace === null || own === null) return this.running ? RUN_PACE : 1;
    return Math.min(RATE.max, Math.max(RATE.min, this.pace / own));
  }

  /** The ground speed its feet keep to now, in m/s: its walk or run's rate times the clip's own speed; 0 for any other clip. */
  get stride(): number {
    const clip = this.baseClip;
    if (!clip || (clip.name !== 'walk' && clip.name !== 'run')) return 0;
    return (this.clipSpeed(clip.name) ?? 0) * this.timeScale;
  }

  /** The rate the clip playing now plays at (1 its own). */
  get timeScale(): number {
    return this.base.current?.timeScale ?? 1;
  }

  /**
   * How long its clip `name` plays once, in ms, and when in it the hand meets what it reaches for
   * (glTF `extras.contact`, A1 #497), in ms; null for a clip its model hasn't.
   */
  clipTiming(name: AnimationName): { ms: number; contactMs: number | null } | null {
    const clip = this.find(name);
    if (!clip || !(clip.duration > 0)) return null;
    const contact = (clip.userData as { contact?: unknown } | undefined)?.contact;
    const contactMs = typeof contact === 'number' && Number.isFinite(contact) && contact >= 0 ? Math.min(contact, clip.duration) * 1000 : null;
    return { ms: clip.duration * 1000, contactMs };
  }

  /** Its height in metres as it was built (0 when it couldn't tell). */
  get tall(): number {
    return this.height;
  }

  /** The clip playing now, by name, if any: the base's, the whole body's for a model played whole. */
  get clip(): string | null {
    return this.baseClip?.name ?? null;
  }

  /** Whether it rests seated and talks so, its upper half over its seat (#496): it turns its chest and head, not itself. */
  get sits(): boolean {
    const base = this.rest && SEATED_RESTS.has(this.rest) ? 'sit' : this.rest;
    return this.top !== null && base !== undefined && SEATED.has(base) && this.find(base) !== null;
  }

  /** Whether it lies on a bed or a sofa (a `lie` effect, schema 1.63). */
  get lies(): boolean {
    return this.rest === 'lie';
  }

  /** The clip its upper half plays now, by name (the base's own unless something plays over it); null for a model played whole. */
  get upper(): string | null {
    return this.top ? (this.upperClip?.name ?? null) : null;
  }

  /** How long it has been in its room, in seconds. */
  private clockS = 0;

  update(dtS: number): void {
    this.clockS += dtS;
    this.mixer.update(dtS);
    this.applyGrounding(dtS);
  }

  /**
   * Keeps characters visually planted on the floor after animation evaluation:
   * - Standing stationary clips: two-bone leg IK locks both feet to their rest floor positions and
   *   flat orientations so hip sway in `idle`, `listen`, `bored`, `smug`, etc. never slides feet.
   * - Walking clips (`walk`, `carry_tray`): lowers `hips` by any positive lift on the lowest foot
   *   so the stance foot always contacts the floor instead of hovering above it.
   * - Running (`run`): removes the small constant contact hover while preserving the flight bounce.
   */
  private applyGrounding(dtS: number): void {
    const rig = this.legRig;
    const clipName = this.baseClip?.name;
    if (!rig || !clipName) return;
    if (this.moving !== null || isDance(clipName)) {
      this.plantWeight = 0;
      return;
    }
    if (WALK_GROUNDED_CLIPS.has(clipName)) {
      this.plantWeight = 0;
      this.groundWalk(rig, false);
      return;
    }
    if (clipName === 'run') {
      this.plantWeight = 0;
      this.groundWalk(rig, true);
      return;
    }
    if (UNPLANTED_CLIPS.has(clipName)) {
      this.plantWeight = 0;
      return;
    }
    this.plantWeight = dtS > 0 ? Math.min(1, this.plantWeight + dtS / PLANT_BLEND_S) : 1;
    this.plantStandingFeet(rig, this.plantWeight);
  }

  private groundWalk(rig: LegRig, running: boolean): void {
    this.object.updateMatrixWorld(true);
    _invRoot.copy(this.object.matrixWorld).invert();
    const ly = localPos(rig.left.foot, _invRoot, _vA).y;
    const ry = localPos(rig.right.foot, _invRoot, _vB).y;
    const deltaY = Math.min(ly, ry) - rig.restFootY;
    if (running) {
      if (deltaY > 0) shiftHipsY(this.object, rig.hips, -Math.min(deltaY, rig.runFloorCap));
      else if (deltaY < 0) shiftHipsY(this.object, rig.hips, -deltaY);
    } else if (Math.abs(deltaY) > 1e-4) {
      shiftHipsY(this.object, rig.hips, -deltaY);
    }
  }

  private plantStandingFeet(rig: LegRig, weight: number): void {
    this.object.updateMatrixWorld(true);
    _invRoot.copy(this.object.matrixWorld).invert();
    this.object.getWorldQuaternion(_rootQuat);
    // If hip movement lifts either hip beyond leg reach, lower hips just enough so feet stay planted.
    let shortfall = 0;
    for (const leg of [rig.left, rig.right]) {
      const hipP = localPos(leg.thigh, _invRoot, _vA);
      const dist = hipP.distanceTo(leg.restFootPos);
      const maxReach = (leg.upperLen + leg.lowerLen) * 0.996;
      if (dist > maxReach) shortfall = Math.max(shortfall, dist - maxReach);
    }
    if (shortfall > 1e-4) {
      shiftHipsY(this.object, rig.hips, -shortfall * weight);
      _invRoot.copy(this.object.matrixWorld).invert();
    }
    solveLegIk(rig.left, weight);
    solveLegIk(rig.right, weight);
  }
}
