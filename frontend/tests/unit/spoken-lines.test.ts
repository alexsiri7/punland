// Dev mode's Lines log (scenes spec, "Fixing a spoken line", Alex 2026-12-22): the lines the game
// says are logged in the dev column, and one fixed there is fixed in Annie and in this game.
import { describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../src/content';
import { type chatEditing, withFixes } from '../../src/app/chatEdits';
import { lineLog } from '../../src/app/spokenLines';
import { storedLines } from '../../src/app/storedLines';
import { type Content, type GameEvent, newGame } from '../../src/domain';

const FREE = '"Punland: free map." Free? In Literal Village, even the free things cost something.';
const fresh = (): Content => structuredClone(loadContent());

/** A log over a session that only tells it events. */
function logged(answer: () => Response, editChat: ReturnType<typeof chatEditing> = vi.fn()) {
  const content = fresh();
  let tell: (events: readonly GameEvent[], step: number | null) => void = () => undefined;
  const fetch = vi.fn(async () => answer());
  const state = newGame(content);
  const { element, chatOver } = lineLog(
    document,
    { content, state },
    { onPlayed: (listener) => void (tell = listener), onChange: () => undefined, has: () => true, here: () => null, chat: () => null, go: async () => true, rechat: async () => true },
    { project: 'p1', token: 't' },
    editChat,
    fetch as unknown as typeof globalThis.fetch,
  );
  const press = (name: string) => [...element.querySelectorAll('button')].find((b) => b.textContent === name)!.click();
  return { content, state, chatOver, element, fetch, press, say: (line: string) => tell([{ type: 'said', line, by: 'player' }], null) };
}

describe('storedLines', () => {
  it('finds a line said word for word, and one with its parts filled in', () => {
    const content = fresh();
    content.rooms['coach-station']!.hotspots[0]!.interactions = [{ verb: 'look', effects: [{ say: 'Posters of {band}, all over town.' }, { say: '{band}!' }] }];
    const lines = storedLines(content);
    expect(lines.find('Posters of The Bird Place, all over town.')).toBe('Posters of {band}, all over town.');
    expect(lines.find('Anything at all!')).toBeNull();
    expect(storedLines(fresh()).find(FREE)).toBe(FREE);
  });
});

describe('The Lines log', () => {
  it('lists the lines newest first, a line said again only once, and one nothing stores with no Edit', () => {
    const { element, say } = logged(() => new Response('{}'));
    say(FREE);
    say('Something nobody wrote.');
    expect([...element.querySelectorAll('li p')].map((p) => p.textContent)).toEqual(['Something nobody wrote.', FREE]);
    expect(element.querySelectorAll('li button')).toHaveLength(1);
    say(FREE);
    expect([...element.querySelectorAll('li p')].map((p) => p.textContent)).toEqual([FREE, 'Something nobody wrote.']);
  });

  it('sends the fix to Annie, and the game says it from then on', async () => {
    const { content, element, fetch, press, say } = logged(() => new Response('{"ok":true,"changed":1}'));
    say(FREE);
    press('Edit');
    element.querySelector('textarea')!.value = 'Free map? In Punland, everything costs something.';
    press('Save to Annie');
    await vi.waitFor(() => expect(element.querySelector('[role=status]')?.textContent).toBe('Saved to Annie.'));
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/projects\/p1\/game\/lines$/);
    expect(JSON.parse(init.body as string)).toEqual({ was: FREE, text: 'Free map? In Punland, everything costs something.' });
    expect(JSON.stringify(content.rooms['coach-station'])).toContain('Free map? In Punland, everything costs something.');
    expect(JSON.stringify(content.rooms['coach-station'])).not.toContain('even the free things');
  });

  it('says why when Annie refuses, keeps the box, and leaves the game as it was', async () => {
    const { content, element, press, say } = logged(() => new Response('{"error":"No stored line says that"}', { status: 404 }));
    say(FREE);
    press('Edit');
    element.querySelector('textarea')!.value = 'Fixed.';
    press('Save to Annie');
    await vi.waitFor(() => expect(element.querySelector('[role=status]')?.textContent).toBe('Not saved: No stored line says that.'));
    expect(element.querySelector('textarea')!.value).toBe('Fixed.');
    expect(JSON.stringify(content.rooms['coach-station'])).toContain('even the free things');
  });
});

describe('Chats in the Lines log', () => {
  const chat = [{ by: 'cop', text: 'Evening.' }, { by: 'player', text: 'Who are you?' }, { by: 'cop', text: 'The law.' }];

  it('logs a chat once it is over, to edit as it was then, and shows it as fixed', () => {
    const editChat = vi.fn<ReturnType<typeof chatEditing>>(async () => undefined);
    const { element, chatOver, press, state } = logged(() => new Response('{}'), editChat);
    const host = document.createElement('div');
    chatOver('cop', chat, host, false);
    expect(element.querySelector('li p')?.textContent).toBe('Evening. (and 2 more lines)');
    press('Edit chat');
    const [character, lines, at, cutscene, past] = editChat.mock.calls[0]!;
    expect([character, lines, at, cutscene, past!.state]).toEqual(['cop', chat, host, false, state]);
    past!.saved([{ by: 'cop', text: 'Evening, son.' }]);
    expect(element.querySelector('li p')?.textContent).toBe('Evening, son.');
    press('Edit chat');
    expect(editChat.mock.calls[1]![1]).toEqual([{ by: 'cop', text: 'Evening, son.' }]);
  });

  it('keeps one entry for a chat put up again, the longest of it', () => {
    const { element, chatOver } = logged(() => new Response('{}'));
    const host = document.createElement('div');
    chatOver('cop', chat.slice(0, 1), host, false);
    chatOver('cop', chat, host, false);
    expect([...element.querySelectorAll('li p')].map((p) => p.textContent)).toEqual(['Evening. (and 2 more lines)']);
    chatOver('bartender', chat.slice(0, 1), host, false);
    expect(element.querySelectorAll('li')).toHaveLength(2);
  });

  it('puts the fixes in the chat: a line emptied goes, one not there to edit stays', () => {
    const fixes = [{ by: 'cop', text: '', was: 'Evening.' }, { by: 'cop', text: 'The law, son.', was: 'The law.' }];
    expect(withFixes(chat, fixes)).toEqual([{ by: 'player', text: 'Who are you?' }, { by: 'cop', text: 'The law, son.' }]);
  });
});
