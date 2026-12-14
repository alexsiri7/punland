import { describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { type Content, type GameState, type MemorySongPick, newGame, SONG_QUALITY_FACTOR, type SongPick } from '../../src/domain';
import type { DialogueBackend } from '../../src/presentation/ui';
import { createSongSheet } from '../../src/presentation/ui/song';
import { PONDER_MS } from '../../src/presentation/ui/speech';
import { FakeRenderer } from './fakes/renderer';
import { BackendDialogue } from '../../src/services/dialogue';
import { edited, files } from './fixtures/content';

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

  it('posts memories and validates both lines and integer 1-5 score in composeMemories', async () => {
    const memories: MemorySongPick[] = [
      { id: 'm1', name: 'M1', fact: 'Fact 1', reminisce: 'Rem 1' },
      { id: 'm2', name: 'M2', fact: 'Fact 2', reminisce: 'Rem 2' },
      { id: 'm3', name: 'M3', fact: 'Fact 3', reminisce: 'Rem 3' },
    ];
    const calls: [string, RequestInit | undefined][] = [];
    const backend = new BackendDialogue({
      game: null,
      base: 'https://api.test',
      headers: () => ({ Authorization: 'Bearer t2' }),
      fetch: async (url, init) => {
        calls.push([String(url), init]);
        return new Response(JSON.stringify({ lines: ['a', 'b', 'c', 'd'], score: 4 }), { status: 200 });
      },
    });
    expect(await backend.composeMemories(memories, facts)).toEqual({ lines: ['a', 'b', 'c', 'd'], score: 4 });
    expect(calls[0]![0]).toBe('https://api.test/song/compose');
    expect(JSON.parse(String(calls[0]![1]?.body))).toEqual({ game: null, memories, state: facts });

    const answering = (body: unknown, status = 200) =>
      new BackendDialogue({
        game: null,
        base: '',
        headers: () => ({}),
        fetch: async () => new Response(JSON.stringify(body), { status }),
      }).composeMemories(memories, facts);
    expect(await answering({ lines: null })).toBeNull();
    expect(await answering({ lines: ['a', 'b'], score: 0 })).toBeNull();
    expect(await answering({ lines: ['a', 'b'], score: 6 })).toBeNull();
    expect(await answering({ lines: ['a', 'b'], score: 3.5 })).toBeNull();
    expect(await answering({ lines: ['a', 'b'], score: '4' })).toBeNull();
    expect(await answering({ lines: ['a', 'b'] })).toBeNull();
  });
});

describe('the song sheet with memories (#543, #544)', () => {
  const memContent = (() => {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats.push({ id: 'lyrics', name: 'Lyrics', start: 0, hidden: true });
    copy['content/knowledge.json'] = {
      questions: [],
      knowledge: [
        { id: 'm1', fact: 'Fact 1', memory: { name: 'Coach', model: 'object/coach', reminisce: 'R1', line: 'Line 1', tags: ['a'] } },
        { id: 'm2', fact: 'Fact 2', memory: { name: 'Crows', model: 'object/flyer', reminisce: 'R2', line: 'Line 2', tags: ['a'] } },
        { id: 'm3', fact: 'Fact 3', memory: { name: 'String', model: 'object/guitar', reminisce: 'R3', line: 'Line 3', tags: ['a'] } },
      ],
    };
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          {
            compose: 3,
            memories: true,
            quality: 'lyrics',
            spots: [
              { x: 250, y: 540 },
              { x: 500, y: 540 },
              { x: 750, y: 540 },
            ],
          },
          { sing: 'La.' },
        ],
      },
    ];
    return loadContent(copy);
  })();

  it('reminisces on memory click, adds/removes via button, calls composeMemories, and hides the numeric score', async () => {
    const asked: MemorySongPick[][] = [];
    const state: GameState = { ...newGame(memContent), room: 'dream', known: ['m1', 'm2', 'm3'] };
    const game = new GameSession(memContent, state, { save: async () => {} });
    const { element: sheet } = createSongSheet(document, game, {
      turn: async () => null,
      composeMemories: async (memories) => {
        asked.push([...memories]);
        return { lines: ['One', 'Two', 'Three', 'Four'], score: 4 };
      },
    });
    game.dispatch({ type: 'begin' });
    expect(sheet.hidden).toBe(false);
    expect(sheet.querySelector<HTMLElement>('.song-focus')!.hidden).toBe(true);

    // Click memory 1 -> reminisce + show "Add to the song" button
    game.dispatch({ type: 'activate', hotspot: 'memory:m1' });
    expect(game.state.saying?.line).toBe('R1');
    const actionBtn = sheet.querySelector<HTMLButtonElement>('.song-action')!;
    expect(actionBtn.textContent).toBe('Add to the song');
    actionBtn.click();
    expect(actionBtn.textContent).toBe('Remove from the song');
    expect([...sheet.querySelectorAll('.song-pick-name')].map((el) => el.textContent)).toEqual(['Coach']);

    // Remove via the slot's remove button, then re-add
    sheet.querySelector<HTMLButtonElement>('.song-remove')!.click();
    expect(actionBtn.textContent).toBe('Add to the song');
    actionBtn.click();

    // Add memory 2 and memory 3 -> composes!
    game.dispatch({ type: 'activate', hotspot: 'memory:m2' });
    actionBtn.click();
    game.dispatch({ type: 'activate', hotspot: 'memory:m3' });
    actionBtn.click();
    expect(sheet.textContent).toContain('Writing the song');
    await settle();

    expect(asked.map((ms) => ms.map((m) => m.id))).toEqual([['m1', 'm2', 'm3']]);
    expect(game.state.song).toMatchObject({ lines: ['One', 'Two', 'Three', 'Four'], score: 4, source: 'model' });
    expect(game.state.stats.lyrics).toBe(4 * SONG_QUALITY_FACTOR);
    expect(sheet.hidden).toBe(true);
    // Score is never shown as a number in the UI.
    expect(sheet.textContent).not.toContain('4');
  });
});

describe('the cat writing the song', () => {
  /** A renderer whose player has every clip, `curious` among them. */
  class Clips extends FakeRenderer {
    clipTiming() {
      return { ms: 500, contactMs: null };
    }
  }

  it('ponders over his head, a thought per pick, until the song comes back, then sings it', async () => {
    vi.useFakeTimers();
    const container = document.createElement('div');
    document.body.append(container);
    try {
      let answer: (lines: string[]) => void = () => {};
      const game = new GameSession(content, { ...newGame(content), room: 'dream' }, { save: async () => {} });
      const renderer = new Clips();
      await playGame(container, game, renderer, {
        turn: async () => null,
        compose: () => new Promise<string[]>((resolve) => (answer = resolve)),
      });
      await vi.advanceTimersByTimeAsync(0);
      game.dispatch({ type: 'activate', hotspot: 'memory:busker' });
      game.dispatch({ type: 'activate', hotspot: 'memory:bartender' });
      await vi.advanceTimersByTimeAsync(0);
      const speech = container.querySelector<HTMLElement>('.speech')!;
      const thoughts: string[] = [];
      for (let i = 0; i < 4; i += 1) {
        expect(speech.hidden).toBe(false);
        expect(speech.classList).toContain('speech-thought');
        expect(speech.classList).toContain('speech-pondering');
        thoughts.push(speech.textContent ?? '');
        await vi.advanceTimersByTimeAsync(PONDER_MS);
      }
      expect(thoughts).toEqual(['Hmm…', 'Busker…', 'Bartender…', '♪ La la… no…']);
      expect(container.dataset.playerAnimation).toBe('curious');

      answer(['Busker by the door', 'Bartender pours some more']);
      await vi.advanceTimersByTimeAsync(0);
      expect(speech.classList).not.toContain('speech-pondering');
      expect(speech.textContent).toBe('"Busker by the door / Bartender pours some more"');
      expect(container.dataset.playerAnimation).not.toBe('curious');
    } finally {
      container.remove();
      vi.useRealTimers();
    }
  });
});
