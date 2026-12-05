import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type Content, type GameState, newGame, type SongPick } from '../../src/domain';
import type { DialogueBackend } from '../../src/presentation/ui';
import { createSongSheet } from '../../src/presentation/ui/song';
import { BackendDialogue } from '../../src/services/dialogue';
import { edited } from './fixtures/content';

// The song being written in the dream, as the player sees it, and the backend asked for it
// (worlds spec, "A song from the dream").

const spots = [
  { x: 300, y: 540 },
  { x: 500, y: 540 },
];

const content: Content = edited({
  'rooms/dream': (room) => {
    room.onStart = [
      {
        effects: [
          { compose: 2, essentials: ['busker', 'bartender'], spots },
          { sing: 'La.' },
        ],
      },
    ];
  },
});

/** In the dream, the song's candidates out. */
function dreaming(backend: DialogueBackend) {
  const state: GameState = { ...newGame(content), room: 'dream' };
  const game = new GameSession(content, state, { save: async () => {} });
  const sheet = createSongSheet(document, game, backend);
  game.dispatch({ type: 'begin' });
  return { game, sheet: sheet.element };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

describe('the song sheet', () => {
  it('lists the picks so far, then asks the backend for the song and sings it', async () => {
    const asked: SongPick[][] = [];
    const { game, sheet } = dreaming({
      turn: async () => null,
      compose: async (picks) => {
        asked.push([...picks]);
        return ['Busker by the door', 'Bartender pours some more'];
      },
    });
    expect(sheet.hidden).toBe(false);
    expect(sheet.textContent).toContain('Pick 2 to sing about');
    game.dispatch({ type: 'activate', hotspot: 'memory:busker' });
    expect([...sheet.querySelectorAll('li')].map((li) => li.textContent)).toEqual(['Busker', '…']);
    game.dispatch({ type: 'activate', hotspot: 'memory:bartender' });
    expect(sheet.textContent).toContain('Writing the song');
    await settle();
    expect(asked.map((picks) => picks.map((p) => p.id))).toEqual([['busker', 'bartender']]);
    expect(game.state.song?.lines).toEqual(['Busker by the door', 'Bartender pours some more']);
    expect(game.state.saying?.line).toBe('"Busker by the door / Bartender pours some more"');
    expect(sheet.hidden).toBe(true);
  });

  it('composes the song itself when the backend has none', async () => {
    const { game } = dreaming({ turn: async () => null, compose: async () => null });
    game.dispatch({ type: 'activate', hotspot: 'memory:busker' });
    game.dispatch({ type: 'activate', hotspot: 'memory:bartender' });
    await settle();
    expect(game.state.song?.lines.join(' ')).toContain('Busker');
  });

  it('composes the song itself with a backend that cannot compose', async () => {
    const { game } = dreaming({ turn: async () => null });
    game.dispatch({ type: 'activate', hotspot: 'memory:busker' });
    game.dispatch({ type: 'activate', hotspot: 'memory:bartender' });
    await settle();
    expect(game.state.song?.lines).toHaveLength(4);
  });
});

describe('BackendDialogue.compose', () => {
  const picks: SongPick[] = [{ id: 'busker', name: 'Busker', kind: 'character', notes: ['talked with the cat at it'] }];
  const facts = { carrying: [], picked_up: [], gathered: [], flags: {}, stats: {}, act: '1', goals: [], visited: [], world: 'dream', shown: [], fired: [], spent: [], pending: [], story: { active: [], reached: [], carrying: [] } };

  it('posts the picks and the game for the player, and returns the lines', async () => {
    const calls: [string, RequestInit | undefined][] = [];
    const backend = new BackendDialogue({
      game: null,
      base: 'https://api.test',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (url, init) => {
        calls.push([String(url), init]);
        return new Response(JSON.stringify({ lines: ['a', 'b'] }), { status: 200 });
      },
    });
    expect(await backend.compose(picks, facts)).toEqual(['a', 'b']);
    expect(calls[0]![0]).toBe('https://api.test/song/compose');
    expect(calls[0]![1]?.headers).toMatchObject({ Authorization: 'Bearer t1' });
    expect(JSON.parse(String(calls[0]![1]?.body))).toEqual({ game: null, picks, state: facts });
  });

  it('returns null for no song, an error, a refusal or something else', async () => {
    const answering = (respond: typeof fetch) =>
      new BackendDialogue({ game: null, base: '', headers: () => ({}), fetch: respond }).compose(picks, facts);
    expect(await answering(async () => new Response(JSON.stringify({ lines: null }), { status: 200 }))).toBeNull();
    expect(await answering(async () => new Response('', { status: 503 }))).toBeNull();
    expect(await answering(() => Promise.reject(new TypeError('offline')))).toBeNull();
    expect(await answering(async () => new Response(JSON.stringify({ lines: [1, 2] }), { status: 200 }))).toBeNull();
  });
});
