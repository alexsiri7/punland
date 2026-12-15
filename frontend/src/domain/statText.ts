import type { Content } from './content';
import type { GameState } from './state';
import { statValue } from './stats';

/**
 * A stat's value in a line: `{stat:<stat-id>}` reads as the stat's value now, e.g. a scale's
 * dial ("The needle points at {stat:sack-weight} kilos."), hidden stats included.
 */
export const STAT_PLACEHOLDER = /\{stat:([^{}\s]+)\}/g;

/** `text` with each `{stat:<id>}` replaced by that stat's value now. */
export function withStats(content: Pick<Content, 'stats'>, state: Pick<GameState, 'stats' | 'band'>, text: string): string {
  if (!text.includes('{stat:')) return text;
  return text.replace(STAT_PLACEHOLDER, (_, id: string) => String(statValue(content, state, id)));
}

/** The stat ids a text's `{stat:<id>}` placeholders name. */
export function statsNamed(text: string): string[] {
  return [...text.matchAll(STAT_PLACEHOLDER)].map((m) => m[1]!);
}
