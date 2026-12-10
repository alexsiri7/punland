import { withBandName } from './band';
import { type Placed, rankOf } from './conditions';
import type { Content } from './content';
import type { GameState } from './state';

/**
 * The rest of the night's bill, in words: `{lineup:<ranking-id>}` in a line reads as the acts on
 * after the player, such as the MC's "Don't go! Next up, {lineup:charts}!" after a show.
 */

/** `{lineup:<ranking-id>}` in content text: the acts on after the player. */
export const LINEUP_PLACEHOLDER = /\{lineup:([^{}\s]+)\}/g;

/** How many acts a lineup names. */
export const LINEUP_SIZE = 3;

/** What a lineup reads as when the ranking has nobody else on it. */
export const NOBODY_ELSE = 'more music';

/**
 * The acts on after the player, in the order they play: the LINEUP_SIZE entries of the ranking
 * nearest above the player (the bigger names close the night), topped up with those nearest below
 * when too few are above; the smallest act first, the night's top act last. The player's own
 * entry is never in it; with no player entry on the ranking, its top acts.
 */
export function lineupOf(content: Content, state: GameState, rankingId: string): Placed[] {
  const ranking = Object.hasOwn(content.rankings, rankingId) ? content.rankings[rankingId]! : undefined;
  if (!ranking) return [];
  const placed = rankOf(content, state, ranking);
  const at = placed.findIndex((p) => p.entry.player === true);
  const nearest = at < 0 ? placed : [...placed.slice(0, at).reverse(), ...placed.slice(at + 1)];
  return nearest
    .slice(0, LINEUP_SIZE)
    .sort((a, b) => b.place - a.place);
}

/**
 * Names in a list, as said: "A", "A and B", "A, B and C"; "A, B, then C" when a name has an "and"
 * of its own ("Elvis Parsley and the Garnishes"), so the list still reads as three acts.
 */
export function sayList(names: readonly string[]): string {
  if (names.length <= 1) return names[0] ?? '';
  const last = names.some((name) => / and /i.test(name)) ? ', then' : ' and';
  return `${names.slice(0, -1).join(', ')}${last} ${names.at(-1)!}`;
}

/** `text` with each `{lineup:<ranking-id>}` replaced by the acts on after the player. */
export function withLineup(content: Content, state: GameState, text: string): string {
  if (!text.includes('{lineup:')) return text;
  return text.replace(LINEUP_PLACEHOLDER, (_, id: string) => {
    const names = lineupOf(content, state, id).map((p) => withBandName(p.name, state.bandName));
    return names.length > 0 ? sayList(names) : NOBODY_ELSE;
  });
}

/** The ranking ids a text's `{lineup:<id>}` placeholders name. */
export function lineupsNamed(text: string): string[] {
  return [...text.matchAll(LINEUP_PLACEHOLDER)].map((m) => m[1]!);
}
