import { type Content, nameOf } from '../domain';
import { createLineLog } from '../presentation/ui';
import { type AnnieRef, saveLineToAnnie } from './chatEdits';
import type { GameSession } from './session';

/**
 * Fixing a line the game says outside a chat (scenes spec, "Dev mode", "Fixing a spoken line",
 * Alex 2026-12-22): on the dev site, playing a game from Annie, the dev column logs each line as it
 * is said, and one fixed there is fixed where Annie stores it, and in the game being played.
 */

/** The content's fields that hold a line said or shown: those Annie's POST /game/lines fixes. */
const LINE_FIELDS: ReadonlySet<string> = new Set([
  'say', 'line', 'text', 'sing', 'caption', 'noUse', 'done', 'refer', 'canned', 'announce', 'right', 'wrong',
  'onWrong', 'missing', 'needMore', 'stay', 'reply', 'opening', 'reminisce', 'endLine', 'ask',
]);

/** Goes through every line field of `value`, putting what `visit` answers in its place. */
function eachLine(value: unknown, visit: (line: string) => string, isLine = false): void {
  if (typeof value !== 'object' || value === null) return;
  const holder = value as Record<string, unknown>;
  for (const [key, held] of Object.entries(holder)) {
    // A list's lines are its field's.
    const line = Array.isArray(value) ? isLine : LINE_FIELDS.has(key);
    if (typeof held !== 'string') eachLine(held, visit, line);
    else if (line) {
      const next = visit(held);
      if (next !== held) holder[key] = next;
    }
  }
}

/** The least of a stored line, its `{…}` left out, that must be in a line said to tell it is that one. */
const LEAST_WORDS = 8;

export interface StoredLines {
  /** The stored line that was said as `said`, its `{band}` and such filled in; null for none. */
  find(said: string): string | null;
  /** Makes every line that says `was` say `text`, in the content being played. */
  fix(was: string, text: string): void;
}

/** The lines `content` stores, indexed when first asked for. */
export function storedLines(content: Content): StoredLines {
  let index: { exact: Map<string, string>; filled: { line: string; words: number; says: RegExp }[] } | null = null;
  const read = () => {
    const exact = new Map<string, string>();
    eachLine(content, (line) => {
      exact.set(line.trim(), line);
      return line;
    });
    const filled = [...exact.values()].flatMap((line) => {
      const parts = line.trim().split(/\{[^{}]+\}/);
      const words = parts.join('').trim().length;
      if (parts.length === 1 || words < LEAST_WORDS) return [];
      const says = new RegExp(`^${parts.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*?')}$`, 'is');
      return [{ line, words, says }];
    });
    // The one with the most words of its own is the closest.
    return { exact, filled: filled.sort((a, b) => b.words - a.words) };
  };
  return {
    find(said) {
      index ??= read();
      const text = said.trim();
      return index.exact.get(text) ?? index.filled.find((f) => f.says.test(text))?.line ?? null;
    },
    fix(was, text) {
      eachLine(content, (line) => (line.trim() === was.trim() ? text : line));
      index = null;
    },
  };
}

/** The dev column's Lines log, following the session from now on. */
export function lineLog(
  doc: Document,
  session: Pick<GameSession, 'content' | 'state' | 'subscribe'>,
  annie: AnnieRef,
  fetch?: typeof globalThis.fetch,
): HTMLElement {
  const stored = storedLines(session.content);
  const log = createLineLog(doc, async (was, text) => {
    const problem = await saveLineToAnnie(annie, was, text, fetch);
    if (problem === null) stored.fix(was, text);
    return problem;
  });
  session.subscribe((event) => {
    if (event.type === 'said') {
      const who = event.by === 'player' ? session.content.protagonist.name : nameOf(session.content, session.state, event.by);
      log.add({ who: event.thought ? `${who} (thinking)` : who, text: event.line, stored: stored.find(event.line) });
    } else if (event.type === 'captioned') log.add({ who: 'Title card', text: event.text, stored: stored.find(event.text) });
    else if (event.type === 'announced') log.add({ who: 'Notice', text: event.text, stored: stored.find(event.text) });
  });
  return log.element;
}
