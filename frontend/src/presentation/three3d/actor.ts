import { type AnimationAction, AnimationClip, AnimationMixer, LoopOnce, type Object3D } from 'three';
import type { AnimationName } from '../renderer';

/** Seconds one clip takes to cross-fade into the next. */
const FADE_S = 0.2;
/** How much faster `walk` plays for a model with no `run` clip. */
const RUN_PACE = 1.8;
/** The asset contract's clips that play once; the rest loop. */
const ONCE: ReadonlySet<string> = new Set<AnimationName>(['pickup', 'use']);

/** A placed model playing its clips (asset contract), with an AnimationMixer of its own. */
export class Actor {
  private readonly mixer: AnimationMixer;
  private current: AnimationAction | null = null;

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
    action.timeScale = name === 'run' && clip.name === 'walk' ? RUN_PACE : 1;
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

  /** The clip playing now, by name, if any. */
  get clip(): string | null {
    return this.current?.getClip().name ?? null;
  }

  update(dtS: number): void {
    this.mixer.update(dtS);
  }
}
