import { type Content, type GameEvent, type GameState, nameOf } from '../domain';
import { type ChatLine, createLineLog, type LoggedChat } from '../presentation/ui';
import { type AnnieRef, type chatEditing, saveLineToAnnie } from './chatEdits';
import type { Rewind, StepId } from './rewind';
import type { GameSession } from './session';

/**
 * Fixing a line the game says outside a chat (scenes spec, "Dev mode", "Fixing a spoken line",
 * Alex 2026-12-22): on the dev site, playing a game from Annie, the dev column logs each line as it
 * is said, and one fixed there is fixed where Annie stores it, and in the game being played. A chat
 * is logged once it is over, to open in the chat editor (app/chatEdits.ts) as it would have been then.
 *
 * The log is also what dev mode steps through (app/rewind.ts): "Go" by a line, a title card, a room
 * or a cutscene's beat goes to it, and "Replay" by a chat has it again.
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

/** What the log says of a chat: its first line, and how many more. */
function chatInShort(lines: readonly ChatLine[]): string {
  const more = lines.length - 1;
  return `${lines[0]?.text ?? ''}${more > 0 ? ` (and ${more} more line${more === 1 ? '' : 's'})` : ''}`;
}

/** Whether one of the two chats is the other so far: the same chat, put up again. */
const sameChat = (a: readonly ChatLine[], b: readonly ChatLine[]): boolean => {
  const [short, long] = a.length <= b.length ? [a, b] : [b, a];
  return short.every((line, i) => line.by === long[i]!.by && line.text === long[i]!.text);
};

/** What happens in a cutscene's beat that no line is said in, in a few words. */
export function beatInShort(content: Content, state: GameState, events: readonly GameEvent[]): string {
  const name = (who: string) =>
    who === 'player'
      ? content.protagonist.name
      : (content.rooms[state.room]?.hotspots.find((h) => h.id === who)?.name ??
        (Object.hasOwn(content.characters, who) ? nameOf(content, state, who) : who));
  const parts = events.flatMap((event): string[] => {
    switch (event.type) {
      case 'entityMoved':
        return [`${name(event.hotspot)} moves`];
      case 'moved':
        return [`${name('player')} walks`];
      case 'wentThrough':
        return [`${name(event.who)} ${event.way === 'in' ? 'comes in' : 'goes out'}`];
      case 'hotspotShown':
        return [`${name(event.hotspot)} appears`];
      case 'hotspotHidden':
        return [`${name(event.hotspot)} goes`];
      case 'playerShown':
        return [`${name('player')} appears`];
      case 'playerHidden':
        return [`${name('player')} goes`];
      case 'performed':
      case 'gestured':
        return [`${name(event.who)} acts`];
      case 'faded':
        return [event.fade === 'out' ? `Fade to ${event.colour}` : 'Fade in'];
      case 'zoomed':
        return [event.hotspot === null ? 'Camera back out' : `Camera on ${name(event.hotspot)}`];
      case 'pulledBack':
        return ['Camera pulls back'];
      case 'itemAdded':
      case 'pickedUp':
        return [`Gets ${content.items[event.item]?.name ?? event.item}`];
      case 'sounded':
        return ['A sound'];
      default:
        return [];
    }
  });
  return [...new Set(parts)].slice(0, 3).join(', ') || 'A pause';
}

export interface SpokenLines {
  readonly element: HTMLElement;
  /** A chat left the drawer: it goes in the log. `host` is where its editor opens. */
  chatOver(character: string, lines: readonly ChatLine[], host: HTMLElement, cutscene: boolean): void;
}

/**
 * The dev column's Lines log, following what `steps` says is played from now on; `annie` is where
 * its lines are fixed and `editChat` opens the chat editor, both only for a game played from Annie.
 */
export function lineLog(
  doc: Document,
  session: Pick<GameSession, 'content' | 'state'>,
  steps: Pick<Rewind, 'onPlayed' | 'onChange' | 'has' | 'here' | 'go' | 'chat' | 'rechat'>,
  annie?: AnnieRef,
  editChat?: ReturnType<typeof chatEditing>,
  fetch?: typeof globalThis.fetch,
): SpokenLines {
  const stored = storedLines(session.content);
  const log = createLineLog(doc, async (was, text) => {
    if (!annie) return 'Not saved: this game is not played from Annie.';
    const problem = await saveLineToAnnie(annie, was, text, fetch);
    if (problem === null) stored.fix(was, text);
    return problem;
  });
  const { content } = session;
  const to = (step: StepId | null) => (step === null ? {} : { step, go: () => void steps.go(step) });
  steps.onPlayed((events, step) => {
    const { state } = session;
    let told = false;
    const add = (who: string, text: string) => {
      told = true;
      log.add({ who, text, ...(annie && { stored: stored.find(text) }), ...to(step) });
    };
    for (const event of events) {
      if (event.type === 'roomChanged') {
        told = true;
        log.addBeat({ who: 'Room', text: `Room: ${content.rooms[event.room]?.place.name ?? event.room}`, ...to(step) });
      } else if (event.type === 'said') {
        const who = event.by === 'player' ? content.protagonist.name : nameOf(content, state, event.by);
        add(event.thought ? `${who} (thinking)` : who, event.line);
      } else if (event.type === 'captioned') add('Title card', event.text);
      else if (event.type === 'announced') add('Notice', event.text);
    }
    if (!told && step !== null) log.addBeat({ who: 'Scene', text: beatInShort(content, state, events), ...to(step) });
  });
  steps.onChange(() => log.mark(steps.has, steps.here()));
  interface Past {
    readonly character: string;
    lines: readonly ChatLine[];
    state: GameState;
    entry?: LoggedChat;
  }
  let last: Past | null = null;
  /** The chat that is over now, to have again. */
  const replay = () => {
    const chat = steps.chat();
    return chat === null ? {} : { step: chat, go: () => void steps.rechat(chat) };
  };
  return {
    element: log.element,
    chatOver(character, lines, host, cutscene) {
      if (last?.character === character && sameChat(last.lines, lines)) {
        if (lines.length > last.lines.length) last.lines = lines;
        last.state = session.state;
        last.entry?.update(chatInShort(last.lines), true, replay());
        return;
      }
      const past: Past = { character, lines, state: session.state };
      const edit = editChat && (() => {
        // One editor at a time: one open may hold fixes not saved yet.
        const open = host.querySelector<HTMLElement>('.chat-editor textarea');
        if (open) return open.focus();
        void editChat(character, past.lines, host, cutscene, {
          state: past.state,
          saved: (fixed) => {
            if (fixed.length === 0) return;
            past.lines = fixed;
            past.entry?.update(chatInShort(fixed));
          },
        });
      });
      past.entry = log.addChat(`Chat with ${nameOf(content, session.state, character)}`, chatInShort(lines), replay(), edit);
      last = past;
    },
  };
}
