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

/** Total minutes in a town day (`00:00`..`23:59` = 0..1439; `24:00` = 1440 for slot ends). */
export const TOWN_MINUTES_PER_DAY = 1440;
/** Highest valid `GameState.townMinute` (`23:59`). The clock clamps here until `endDay`. */
export const TOWN_MAX_MINUTE = TOWN_MINUTES_PER_DAY - 1;
/** Morning start of the town clock (`09:00` = 540, schema 1.61, #684). */
export const TOWN_MORNING_MINUTE = 9 * 60;
/** Afternoon boundary (`12:00` = 720). */
export const TOWN_AFTERNOON_MINUTE = 12 * 60;
/** Evening boundary (`17:00` = 1020). */
export const TOWN_EVENING_MINUTE = 17 * 60;
/** Real milliseconds per town game minute during room ticks (3 real seconds = 1 game minute). */
export const TOWN_MS_PER_MINUTE = 3000;
/** Town minutes added when travelling between rooms (`goTo` / `goBack`). */
export const TOWN_TRAVEL_MINUTES = 5;

/** Coarse parts of a town day derived from `townMinute`. */
export const TIMES_OF_DAY = ['morning', 'afternoon', 'evening'] as const;
export type TimeOfDay = (typeof TIMES_OF_DAY)[number];

/** Clamp a town clock minute to an integer in `[0, TOWN_MAX_MINUTE]`, defaulting non-finite values to morning. */
export function clampTownMinute(minute: number): number {
  if (!Number.isFinite(minute)) return TOWN_MORNING_MINUTE;
  return Math.max(0, Math.min(TOWN_MAX_MINUTE, Math.floor(minute)));
}

/** Part of the day for `minute`: morning (< 12:00), afternoon (12:00–16:59), or evening (>= 17:00). */
export function timeOfDayOf(minute: number): TimeOfDay {
  const m = clampTownMinute(minute);
  if (m < TOWN_AFTERNOON_MINUTE) return 'morning';
  if (m < TOWN_EVENING_MINUTE) return 'afternoon';
  return 'evening';
}

const CLOCK_TIME = /^(\d{2}):(\d{2})$/;

/**
 * Parse `"HH:MM"` into minutes since midnight (`0..1439`, or `1440` for `"24:00"` when
 * `allowMidnightEnd` is true). Returns `null` for malformed strings or out-of-range values.
 */
export function parseTownTime(value: string, allowMidnightEnd = false): number | null {
  const match = CLOCK_TIME.exec(value);
  if (!match) return null;
  const hours = Number(match[1]);
  const minutes = Number(match[2]);
  if (allowMidnightEnd && hours === 24 && minutes === 0) return TOWN_MINUTES_PER_DAY;
  if (hours < 0 || hours > 23 || minutes < 0 || minutes > 59) return null;
  return hours * 60 + minutes;
}

/** Format a town minute (`0..1440`) as `"HH:MM"`. */
export function formatTownTime(minute: number): string {
  const clamped = Number.isFinite(minute) ? Math.max(0, Math.min(TOWN_MINUTES_PER_DAY, Math.floor(minute))) : TOWN_MORNING_MINUTE;
  const hours = Math.floor(clamped / 60);
  const mins = clamped % 60;
  return `${String(hours).padStart(2, '0')}:${String(mins).padStart(2, '0')}`;
}

/**
 * Step `(townMinute, townClockMs)` forward by `dtMs` milliseconds without floating-point drift.
 * Clamps at `TOWN_MAX_MINUTE` (`23:59`) so the clock stays in late evening until `endDay`.
 */
export function advanceTownClock(
  townMinute: number,
  townClockMs: number,
  dtMs: number,
): { townMinute: number; townClockMs: number } {
  const base = clampTownMinute(townMinute);
  const carry = Number.isFinite(townClockMs) && townClockMs > 0 ? townClockMs : 0;
  if (base >= TOWN_MAX_MINUTE) return { townMinute: TOWN_MAX_MINUTE, townClockMs: 0 };
  if (dtMs <= 0 || !Number.isFinite(dtMs)) return { townMinute: base, townClockMs: carry };
  const totalMs = carry + dtMs;
  const delta = Math.floor(totalMs / TOWN_MS_PER_MINUTE);
  if (delta <= 0) return { townMinute: base, townClockMs: totalMs };
  const next = Math.min(TOWN_MAX_MINUTE, base + delta);
  return {
    townMinute: next,
    townClockMs: next >= TOWN_MAX_MINUTE ? 0 : totalMs - delta * TOWN_MS_PER_MINUTE,
  };
}
