import type { BandMember } from './band';
import type { ComputedStatAmount, Content, HighestTie, Stat, StatId, StatOffset } from './content';
import type { GameState } from './state';

/** The career stat whose value is derived from the current band size (#606). */
export const MUSICIANS_STAT = 'musicians';

/** Minimal state shape needed to read a stat value or resolve `highest` ties. */
type StatState = Pick<GameState, 'stats'> & {
  band?: readonly BandMember[] | undefined;
  inventory?: Pick<GameState['inventory'], 'carried'> | undefined;
  stamps?: GameState['stamps'];
};

/** Whether `content` defines a non-sum `musicians` stat that tracks band size. */
export function hasMusiciansStat(content: Pick<Content, 'stats'>): boolean {
  return content.stats.some((s) => s.id === MUSICIANS_STAT && !s.sumOf);
}

/**
 * A stat's value now (progress spec, "Career stats"): a stat of its own as the state holds it, or
 * the sum of its parts for one that adds others up (`sumOf`), however deep; one with `plusCarried`
 * (schema 1.93) adds the numbers of the items the player carries now. The `musicians` stat
 * always equals the current band size (#606). A stat the content doesn't have is 0, as a stat a
 * state has no value for is.
 */
export function statValue(content: Pick<Content, 'stats'>, state: StatState, id: string): number {
  const stat = content.stats.find((s) => s.id === id);
  if (stat?.sumOf) return tidy(stat.sumOf.reduce((sum, part) => sum + statValue(content, state, part), 0));
  if (id === MUSICIANS_STAT && stat && state.band !== undefined) return state.band.length;
  const carried = carriedAmount(stat, state);
  return carried === 0 ? (state.stats[id] ?? 0) : tidy((state.stats[id] ?? 0) + carried);
}

/**
 * A sum of fractions without floating-point dust: 4 + 0.9 + 0.1 kilos is 5, in any order, so a
 * scale reads "20" and holds at least 20, never 19.999999999999996.
 */
function tidy(value: number): number {
  return Math.round(value * 1e9) / 1e9;
}

/** What a stat with `plusCarried` (schema 1.93) adds for the items the player carries now. */
function carriedAmount(stat: Stat | undefined, state: StatState): number {
  const per = stat?.plusCarried;
  if (!per || !state.inventory) return 0;
  return state.inventory.carried.reduce((sum, item) => sum + (Object.hasOwn(per, item) ? per[item]! : 0), 0);
}

/** A number, or another stat's value plus its offset (schema 1.21). */
export function statAmount(content: Pick<Content, 'stats'>, state: StatState, amount: number | StatOffset): number {
  return typeof amount === 'number' ? amount : statValue(content, state, amount.stat) + (amount.plus ?? 0);
}

/**
 * Evaluates a `changeStat.by` amount (progress spec, "Career stats", schema 1.54, #539):
 * a fixed number, or `stat × (times ?? 1) + (plus ?? 0)`, capped at `max` when given.
 * A computed (`sumOf`) stat or `musicians` may be the source.
 */
export function changeStatAmount(
  content: Pick<Content, 'stats'>,
  state: StatState,
  by: number | ComputedStatAmount,
): number {
  if (typeof by === 'number') return by;
  const raw = statValue(content, state, by.stat) * (by.times ?? 1) + (by.plus ?? 0);
  return by.max !== undefined ? Math.min(raw, by.max) : raw;
}

/**
 * Which stat of `among` is highest now (schema 1.22, 1.54):
 * - `tie: 'first'` (default): on a tie, the one listed first in `among`.
 * - `tie: 'recent'` (#540): on a tie, the one raised most recently (`state.stamps?.stats?.[id]?.step`);
 *   if none of the tied stats was ever raised (or they tie on the same step), the one listed first.
 */
export function highestOf(
  content: Pick<Content, 'stats'>,
  state: StatState,
  among: readonly string[],
  tie: HighestTie = 'first',
): string | undefined {
  const raisedAt = (id: string): number => {
    const stats = state.stamps?.stats;
    return stats && Object.hasOwn(stats, id) ? stats[id]!.step : -1;
  };
  let best: { id: string; value: number; step: number } | undefined;
  for (const id of among) {
    const value = statValue(content, state, id);
    const step = tie === 'recent' ? raisedAt(id) : -1;
    if (!best || value > best.value || (tie === 'recent' && value === best.value && step > best.step)) {
      best = { id, value, step };
    }
  }
  return best?.id;
}

/**
 * The stats that add up `stat`, however deep, outermost last: when `stat` changes, each of these
 * changes with it.
 */
export function sumsOf(content: Pick<Content, 'stats'>, stat: string): StatId[] {
  const found: StatId[] = [];
  const visit = (id: string) => {
    for (const s of content.stats) {
      if (s.sumOf?.includes(id as StatId) && !found.includes(s.id)) {
        found.push(s.id);
        visit(s.id);
      }
    }
  };
  visit(stat);
  return found;
}
