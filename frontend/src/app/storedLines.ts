import type { Content } from '../domain';

/** The content's fields that hold a line said or shown: those Annie's POST /game/lines fixes. */
const LINE_FIELDS: ReadonlySet<string> = new Set([
  'say', 'line', 'text', 'sing', 'caption', 'snap', 'noUse', 'done', 'refer', 'canned', 'announce', 'right', 'wrong',
  'onWrong', 'missing', 'needMore', 'stay', 'reply', 'opening', 'reminisce', 'endLine', 'ask', 'prompt',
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
  /**
   * The stored line `by` ('player', or a character's id) says as `said` by itself, when something
   * happens (an effect's `say`), its `{band}` and such as they are stored; null when it is no such
   * line. What the player says to a character (`to`) is a question of his, not one of these.
   */
  automatic(by: string, said: string): string | null;
  /** What the player says to `character` in the rooms' scenes (`say` with `to`), as stored. */
  saidTo(character: string): readonly string[];
  /** Makes every line that says `was` say `text`, in the content being played. */
  fix(was: string, text: string): void;
}

/** Finds which of `lines` was said, word for word or with its parts filled in. */
function finder(lines: Iterable<string>): (said: string) => string | null {
  const exact = new Map([...lines].map((line) => [line.trim(), line]));
  const filled = [...exact.values()].flatMap((line) => {
    const parts = line.trim().split(/\{[^{}]+\}/);
    const words = parts.join('').trim().length;
    if (parts.length === 1 || words < LEAST_WORDS) return [];
    const says = new RegExp(`^${parts.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*?')}$`, 'is');
    return [{ line, words, says }];
  });
  // The one with the most words of its own is the closest.
  filled.sort((a, b) => b.words - a.words);
  return (said) => exact.get(said.trim()) ?? filled.find((f) => f.says.test(said.trim()))?.line ?? null;
}

/** Every `say` in `value` that `key` answers a character for, by that character. */
function sayings(value: unknown, key: (say: Record<string, unknown>) => unknown, into = new Map<string, string[]>()): Map<string, string[]> {
  if (typeof value !== 'object' || value === null) return into;
  const { say } = value as { say?: unknown };
  const who = typeof say === 'string' ? key(value as Record<string, unknown>) : undefined;
  if (typeof say === 'string' && typeof who === 'string') into.set(who, [...(into.get(who) ?? []), say]);
  for (const held of Object.values(value)) sayings(held, key, into);
  return into;
}

/** Who says a line by itself; a deal's `say` (it has `asks`) is the player's offer, a button of his. */
const speaker = ({ by = 'player', to, asks }: Record<string, unknown>): unknown => (to === undefined && asks === undefined ? by : undefined);

const known = new WeakMap<Content, StoredLines>();

/** The lines `content` stores, indexed when first asked for; the same ones for whoever asks, so a fix is everyone's. */
export function storedLines(content: Content): StoredLines {
  const before = known.get(content);
  if (before) return before;
  let all: ReturnType<typeof finder> | null = null;
  let automatic: Map<string, ReturnType<typeof finder>> | null = null;
  let asked: Map<string, string[]> | null = null;
  const lines: StoredLines = {
    find(said) {
      if (!all) {
        const every: string[] = [];
        eachLine(content, (line) => {
          every.push(line);
          return line;
        });
        all = finder(every);
      }
      return all(said);
    },
    automatic(by, said) {
      automatic ??= new Map([...sayings(content, speaker)].map(([who, says]) => [who, finder(says)]));
      return automatic.get(by)?.(said) ?? null;
    },
    saidTo(character) {
      asked ??= sayings(content.rooms, ({ to }) => to);
      return asked.get(character) ?? [];
    },
    fix(was, text) {
      eachLine(content, (line) => (line.trim() === was.trim() ? text : line));
      all = null;
      automatic = null;
      asked = null;
    },
  };
  known.set(content, lines);
  return lines;
}
