import type { BandMember } from './band';
import type { AgoTarget, Content } from './content';
import { statValue } from './stats';

/**
 * A story-step clock snapshot (progress spec, "Story steps", schema 1.49, #538): recorded when a
 * flag is set, a character is talked with, a goal is shown, or a stat is raised. Keeps the story
 * step count, the week number, and each stat's value at that moment so `ago` conditions can count
 * in actions, in weeks (`of: "week"`), or on any counter stat (`of: <stat>`).
 */
export interface Stamp {
  step: number;
  week?: number;
  day?: number;
  stats?: Record<string, number>;
}

/** Stamps kept in `GameState.stamps`. */
export interface Stamps {
  /** Last time each flag was set via `set`. */
  flags?: Record<string, Stamp>;
  /** Last time the player talked with each character (#538). */
  talked?: Record<string, Stamp>;
  /** When each goal was shown (or reached while hidden). */
  shown?: Record<string, Stamp>;
  /** When each deal was stated (revealed), as `<character>/<deal>`, for deal hint clocks (#553). */
  stated?: Record<string, Stamp>;
  /** Last time each stat went up (via `changeStat` with `by > 0` or a band member's `raises`). */
  stats?: Record<string, Stamp>;
  /** When each character last joined the band, for their settling-in grace (#608). */
  joined?: Record<string, Stamp>;
  /** When each character last left the band (#608). */
  left?: Record<string, Stamp>;
}

/** Minimal state shape needed to take or read a clock stamp. */
export interface ClockState {
  steps: number;
  week?: number;
  day?: number;
  stats: Record<string, number>;
  band?: readonly BandMember[];
  stamps?: Stamps;
  met: Record<string, { how: string; room: string }>;
}

/** Take a snapshot of the current story step, week, day, and every stat value. */
export function stampNow(content: Content, state: Pick<ClockState, 'steps' | 'week' | 'day' | 'stats' | 'band'>): Stamp {
  const stats: Record<string, number> = {};
  for (const stat of content.stats) {
    stats[stat.id] = statValue(content, state, stat.id);
  }
  const week = state.week ?? 0;
  const day = state.day ?? 0;
  return {
    step: state.steps,
    ...(week > 0 && { week }),
    ...(day > 0 && { day }),
    ...(Object.keys(stats).length > 0 && { stats }),
  };
}

/** Look up the stamp for an `ago` target (`flag`, `talked`, or `shown`), or undefined if it never happened. */
export function stampOf(state: ClockState, target: AgoTarget): Stamp | undefined {
  if ('flag' in target) {
    const flags = state.stamps?.flags;
    return flags && Object.hasOwn(flags, target.flag) ? flags[target.flag] : undefined;
  }
  if ('talked' in target) {
    const talked = state.stamps?.talked;
    return talked && Object.hasOwn(talked, target.talked) ? talked[target.talked] : undefined;
  }
  const shown = state.stamps?.shown;
  return shown && Object.hasOwn(shown, target.shown) ? shown[target.shown] : undefined;
}

/** Whether an `ago` condition holds of `state`: target happened and at least `steps` have elapsed on actions, `week`, or `of` stat. */
export function agoHolds(
  content: Content,
  state: ClockState,
  target: AgoTarget,
  steps: number,
  of?: string,
  fallbackStamp?: Stamp,
): boolean {
  const stamp = stampOf(state, target) ?? fallbackStamp;
  if (!stamp) return false;
  if (of === undefined) return state.steps - stamp.step >= steps;
  if (of === 'week' && !content.stats.some((s) => s.id === 'week')) {
    return (state.week ?? 0) - (stamp.week ?? 0) >= steps;
  }
  if (of === 'day' && !content.stats.some((s) => s.id === 'day')) {
    return (state.day ?? 0) - (stamp.day ?? 0) >= steps;
  }
  const then = stamp.stats && Object.hasOwn(stamp.stats, of) ? stamp.stats[of]! : 0;
  return statValue(content, state, of) - then >= steps;
}

/** Clone a Stamp cleanly for saves and immutable state updates. */
export function cloneStamp(stamp: Stamp): Stamp {
  return {
    step: stamp.step,
    ...(stamp.week !== undefined && { week: stamp.week }),
    ...(stamp.day !== undefined && stamp.day > 0 && { day: stamp.day }),
    ...(stamp.stats !== undefined && { stats: { ...stamp.stats } }),
  };
}

/** Record a stamp into `state.stamps` under `bucket` (`flags`, `shown`, or `stats`). */
export function withStamp(stamps: Stamps | undefined, bucket: keyof Stamps, key: string, stamp: Stamp): Stamps {
  const prev = stamps?.[bucket] ?? {};
  return {
    ...stamps,
    [bucket]: { ...prev, [key]: stamp },
  };
}
