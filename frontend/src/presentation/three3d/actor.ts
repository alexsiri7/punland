import { type AnimationAction, AnimationClip, AnimationMixer, Box3, LoopOnce, type Object3D, Vector3 } from 'three';
import type { AnimationName } from '../renderer';

/** Seconds one clip takes to cross-fade into the next. */
const FADE_S = 0.2;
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
const ONCE: ReadonlySet<string> = new Set<AnimationName>(['pickup', 'use']);

/** A placed model playing its clips (asset contract), with an AnimationMixer of its own. */
export class Actor {
  private readonly mixer: AnimationMixer;
  private current: AnimationAction | null = null;
  /** How fast it goes over the ground now, in m/s; null while it isn't being moved (walk and run play at their own rate). */
  private pace: number | null = null;
  /** Its hip height in metres, its walk's stride, measured as it is built (0 if it has no `hips` bone). */
  private readonly hips: number;
  /** Its height in metres, as it is built. */
  private readonly height: number;

  /**
   * `rest`: the clip it plays for `idle` when its model has it, such as `sit` for a seated
   * placement. `phaseS`: optional starting offset in seconds so characters in the same room
   * breathe naturally out of phase rather than in lockstep.
   */
  constructor(
    readonly object: Object3D,
    private readonly rest?: AnimationName,
    phaseS = 0,
  ) {
    this.mixer = new AnimationMixer(object);
    object.updateMatrixWorld(true);
    const base = object.getWorldPosition(new Vector3()).y;
    const hips = object.getObjectByName('hips');
    this.hips = hips ? Math.max(0, hips.getWorldPosition(new Vector3()).y - base) : 0;
    const box = new Box3().setFromObject(object);
    this.height = box.isEmpty() ? 0 : box.max.y - box.min.y;
    this.play('idle');
    if (phaseS > 0 && this.current) this.mixer.update(phaseS);
  }

  /**
   * Cross-fades to the clip, or to `idle` when the model lacks it (only `idle` and `walk` are
   * required); a model with neither stays as it is.
   */
  play(name: AnimationName): void {
    const find = (clip: string) => AnimationClip.findByName(this.object.animations, clip);
    if (name === 'idle' && this.rest && find(this.rest)) name = this.rest;
    const clip = find(name) ?? (name === 'run' ? find('walk') : null) ?? find('idle');
    if (!clip) return;
    const action = this.mixer.clipAction(clip);
    action.timeScale = this.rate(clip, name);
    if (action === this.current) return;
    action.reset();
    if (ONCE.has(clip.name)) {
      action.setLoop(LoopOnce, 1);
      action.clampWhenFinished = true;
    }
    action.play();
    if (this.current) action.crossFadeFrom(this.current, FADE_S, false);
    this.current = action;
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
    const current = this.current;
    if (!current) return;
    const clip = current.getClip();
    if (clip.name === 'walk' || clip.name === 'run') current.timeScale = this.rate(clip, this.running ? 'run' : clip.name);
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
    const clip = this.current?.getClip();
    if (!clip || (clip.name !== 'walk' && clip.name !== 'run')) return 0;
    return (this.clipSpeed(clip.name) ?? 0) * this.timeScale;
  }

  /** The rate the clip playing now plays at (1 its own). */
  get timeScale(): number {
    return this.current?.timeScale ?? 1;
  }

  /** The clip playing now, by name, if any. */
  get clip(): string | null {
    return this.current?.getClip().name ?? null;
  }

  update(dtS: number): void {
    this.mixer.update(dtS);
  }
}
