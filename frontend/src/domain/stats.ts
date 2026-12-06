import type { Content, StatId, StatOffset } from './content';
import type { GameState } from './state';

/**
 * A stat's value now (progress spec, "Career stats"): a stat of its own as the state holds it, or
 * the sum of its parts for one that adds others up (`sumOf`), however deep. A stat the content
 * doesn't have is 0, as a stat a state has no value for is.
 */
export function statValue(content: Pick<Content, 'stats'>, state: Pick<GameState, 'stats'>, id: string): number {
  const stat = content.stats.find((s) => s.id === id);
  if (stat?.sumOf) return stat.sumOf.reduce((sum, part) => sum + statValue(content, state, part), 0);
  return state.stats[id] ?? 0;
}

/** A number, or another stat's value plus its offset (schema 1.21). */
export function statAmount(content: Pick<Content, 'stats'>, state: Pick<GameState, 'stats'>, amount: number | StatOffset): number {
  return typeof amount === 'number' ? amount : statValue(content, state, amount.stat) + (amount.plus ?? 0);
}

/** Which stat of `among` is highest now: on a tie, the one listed first (schema 1.22). */
export function highestOf(content: Pick<Content, 'stats'>, state: Pick<GameState, 'stats'>, among: readonly string[]): string | undefined {
  let best: { id: string; value: number } | undefined;
  for (const id of among) {
    const value = statValue(content, state, id);
    if (!best || value > best.value) best = { id, value };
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
