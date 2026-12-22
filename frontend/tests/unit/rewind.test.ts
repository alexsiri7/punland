import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type DialogueTurn, newGame, type Effect } from '../../src/domain';
import { editedRoom } from './fixtures/content';
import { FakeRenderer } from './fakes/renderer';

// Dev mode's step back (app/rewind.ts; scenes spec, "Stepping back on the dev site").

const scene: Effect[] = [
  { say: 'One.' },
  { move: 'flyer', to: { x: 300, y: 520 } },
  { say: 'Two.' },
  { fade: 'out', ms: 400 },
  { set: 'met', to: true },
  { say: 'Three.' },
  { fade: 'in', ms: 400 },
  { say: 'Four.' },
] as Effect[];

async function play(talk?: Effect[]) {
  const content = editedRoom('street', (room) => {
    room.onStart = [{ when: [{ not: { flag: 'met' } }], effects: scene }];
    if (talk) {
      room.hotspots.push({
        id: 'busker',
        name: 'Busker',
        verb: 'Talk to',
        target: { entity: 'busker', at: { x: 400, y: 520 } },
        walkTo: { x: 400, y: 550 },
        interactions: [{ verb: 'talk', effects: talk }],
      });
    }
  });
  document.body.innerHTML = '<main><div id="game"></div></main>';
  const container = document.querySelector<HTMLElement>('#game')!;
  const save = vi.fn(async () => {});
  const session = new GameSession(content, newGame(content), { save });
  const renderer = new FakeRenderer();
  // Each turn says what it changed, as the dev site's backend does.
  let turns = 0;
  const turn = vi.fn(async (): Promise<DialogueTurn> => {
    turns += 1;
    const debug = { brief: '', offered: [], settled: null, done: false, by_model: true, before: `after ${turns - 1} turns` };
    return { line: `Answer ${turns}.`, options: [{ text: 'Go on.' }], ended: false, debug };
  });
  const restore = vi.fn(async () => true);
  await playGame(container, session, renderer, { turn, restore }, {}, { on: () => true, set: () => {} });
  /** The "," and "." keys' steps back and on, and the dev column's buttons. */
  const press = async (name: RegExp) => {
    const key = name.source === 'Back' ? ',' : name.source === 'Next' ? '.' : null;
    if (key) {
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
      await vi.advanceTimersByTimeAsync(0);
      return;
    }
    const button = [...document.querySelectorAll<HTMLButtonElement>('.dev-steps button')].find((b) => name.test(b.textContent!))!;
    renderer.step(0);
    expect(button.disabled, `${name} can be pressed`).toBe(false);
    button.click();
    await vi.advanceTimersByTimeAsync(0);
  };
  const speech = () => {
    const line = container.querySelector<HTMLElement>('.speech')!;
    return line.hidden ? '' : line.textContent;
  };
  /** Skips on, as "." does, until `line` is up. */
  const until = (line: string) => {
    for (let i = 0; i < 20 && speech() !== line; i++) session.dispatch({ type: 'skip' });
    expect(speech()).toBe(line);
  };
  /** Plays on for `ms`, a frame at a time. */
  const run = async (ms: number) => {
    for (let t = 0; t < ms; t += 50) {
      await vi.advanceTimersByTimeAsync(50);
      renderer.step(50);
    }
  };
  /** The Lines list's rows, newest first, and its Go (or Replay) by a row. */
  const rows = () => [...document.querySelectorAll<HTMLLIElement>('.dev-lines li')];
  const row = (text: string) => rows().find((r) => r.querySelector('p')!.textContent!.startsWith(text))!;
  const go = async (text: string) => {
    row(text).querySelector<HTMLButtonElement>('button')!.click();
    await vi.advanceTimersByTimeAsync(0);
  };
  return { rows, row, go, container, session, renderer, save, turn, restore, press, speech, until, run };
}

describe('stepping back', () => {
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => void vi.useRealTimers());

  it('goes back a line or beat at a time, the state and the scene with it, and holds there', async () => {
    const game = await play();
    game.until('Three.');
    expect(game.session.state.flags.met).toBe(true);
    const fade = game.container.querySelector<HTMLElement>('.fade')!;
    expect(fade.style.opacity).toBe('1');
    const saves = game.save.mock.calls.length;

    await game.press(/Back/); // The fade out.
    expect(game.session.state.flags.met).toBeUndefined();
    await game.press(/Back/);
    expect(game.speech()).toBe('Two.');
    expect(fade.style.opacity).toBe('0');
    expect(game.session.state.placed['street/flyer']).toEqual({ x: 300, y: 520 });
    // Held: the line stays up however long, with no Skip button over the scene.
    await game.run(20_000);
    expect(game.speech()).toBe('Two.');
    expect(game.container.querySelector<HTMLElement>('.skip-cutscene')!.hidden).toBe(true);

    await game.press(/Back/); // The flyer's move.
    await game.press(/Back/);
    expect(game.speech()).toBe('One.');
    expect(game.session.state.placed).toEqual({});
    expect(game.save.mock.calls.length).toBe(saves);
    await game.press(/Back/); // Nothing before it.
    expect(game.speech()).toBe('One.');
  });

  it('goes on a step at a time with Next, held, and plays to the end with Play', async () => {
    const game = await play();
    game.until('Two.');
    await game.press(/Back/);
    await game.press(/Next/);
    expect(game.speech()).toBe('Two.');
    await game.run(10_000);
    expect(game.speech()).toBe('Two.');
    await game.press(/Play/);
    await game.run(20_000);
    expect(game.session.state.cue).toBeNull();
    expect(game.session.state.flags.met).toBe(true);
    // Once it is over, Back is to its last line.
    await game.press(/Back/);
    expect(game.speech()).toBe('Four.');
  });

  it('pauses anywhere, and anything the player does plays on', async () => {
    const game = await play();
    game.until('One.');
    await game.press(/Pause/);
    await game.run(10_000);
    expect(game.speech()).toBe('One.');
    game.session.dispatch({ type: 'walk', to: { x: 400, y: 560 } });
    expect(game.session.paused).toBe(false);
    await game.run(4_000);
    expect(game.speech()).not.toBe('One.');
  });

  it('goes back to before a conversation from inside it, asking the AI nothing', async () => {
    const game = await play();
    game.until('Four.');
    game.session.dispatch({ type: 'skip' });
    expect(game.session.state.cue).toBeNull();
    game.session.dispatch({ type: 'begin', talk: 'busker' } as never);
    expect(game.session.state.talking).toBe('busker');
    const asked = game.turn.mock.calls.length;
    await game.press(/Back/); // Just before the talk, its last line long gone.
    expect(game.session.state.talking).toBeUndefined();
    expect(game.speech()).not.toBe('Three.');
    await game.press(/Back/);
    expect(game.session.state.talking).toBeUndefined();
    expect(game.speech()).toBe('Four.');
    expect(game.container.querySelector<HTMLElement>('.dialogue')!.hidden).toBe(true);
    expect(game.turn.mock.calls.length).toBe(asked);
  });

  it('undoes a chat that is over, and has it again as it is written now', async () => {
    const talk = [{ say: 'Oi, you.', by: 'busker' }, { set: 'greeted', to: true }, { talk: 'busker' }] as Effect[];
    const game = await play(talk);
    for (let i = 0; i < 20 && game.session.state.cue; i++) game.session.dispatch({ type: 'skip' });
    const before = game.session.state.flags;
    const meet = async () => {
      for (let i = 0; i < 200 && game.session.state.talking === undefined; i++) await game.run(50);
      expect(game.session.state.talking).toBe('busker');
      await vi.advanceTimersByTimeAsync(0);
    };
    game.session.dispatch({ type: 'activate', hotspot: 'busker' });
    await meet();
    [...game.container.querySelectorAll<HTMLButtonElement>('.dialogue li button')].find((b) => /Go on/.test(b.textContent!))!.click();
    await vi.advanceTimersByTimeAsync(0);
    expect(game.turn).toHaveBeenCalledTimes(2);
    game.session.dispatch({ type: 'leave' });
    expect(game.session.state.flags.greeted).toBe(true);
    const saves = game.save.mock.calls.length;

    // Back to before it: what it changed is undone, and the character forgets it.
    await game.press(/Back/);
    while (game.session.state.flags.greeted) await game.press(/Back/);
    expect(game.session.state.flags).toEqual(before);
    expect(game.session.state.talking).toBeUndefined();
    expect(game.restore).not.toHaveBeenCalled(); // Not until there is another turn.
    expect(game.save.mock.calls.length).toBe(saves);

    // Had again, then replayed with its line edited meanwhile.
    game.session.dispatch({ type: 'activate', hotspot: 'busker' });
    await meet();
    expect(game.restore.mock.calls).toEqual([['busker', 'after 0 turns']]);
    const asked = game.turn.mock.calls.length;
    const busker = game.session.content.rooms.street!.hotspots.find((h) => h.id === 'busker')!;
    (busker.interactions[0]!.effects[0] as { say: string }).say = 'Oi, cat.';
    const lines: string[] = [];
    game.session.subscribe((event) => void (event.type === 'said' && !game.session.replaying && lines.push(event.line)));
    await game.press(/Replay chat/);
    expect(game.session.paused).toBe(false);
    await meet();
    expect(lines).toContain('Oi, cat.');
    expect(game.restore).toHaveBeenCalledTimes(2);
    expect(game.turn.mock.calls.length).toBe(asked + 1);
    expect(game.container.querySelector<HTMLElement>('.dialogue')!.hidden).toBe(false);
    // And again, from inside it.
    await game.press(/Replay chat/);
    await meet();
    expect(game.container.querySelector<HTMLElement>('.dialogue')!.textContent).toContain(`Answer ${game.turn.mock.calls.length}.`);
  });

  it('goes to any step picked from the list, back and on again, until something else happens', async () => {
    const game = await play();
    game.until('Four.');
    expect(game.rows().map((r) => r.querySelector('p')!.textContent)).toEqual([
      'Four.', 'Fade in', 'Three.', 'Fade to black', 'Two.', expect.stringMatching(/moves$/), 'One.',
    ]);
    await game.go('One.');
    expect(game.speech()).toBe('One.');
    expect(game.session.paused).toBe(true);
    expect(game.session.state.placed).toEqual({});
    expect(game.row('One.').getAttribute('aria-current')).toBe('step');
    // On again, past where it went back to.
    await game.go('Three.');
    expect(game.speech()).toBe('Three.');
    expect(game.session.state.flags.met).toBe(true);
    expect(game.row('One.').hasAttribute('aria-current')).toBe(false);
    expect(game.rows()).toHaveLength(7);
    // Something new happens: what came after is no more to go to, its lines there to read and fix.
    await game.go('One.');
    await game.press(/Next/);
    expect(game.row('Two.').querySelector('button')).toBeNull();
    expect(game.rows().map((r) => r.querySelector('p')!.textContent)).not.toContain('Fade to black');
    game.until('Four.');
    expect(game.rows()).toHaveLength(7);
    await game.go('Two.');
    expect(game.speech()).toBe('Two.');
  });

  it('has a chat in the list again', async () => {
    const game = await play([{ set: 'greeted', to: true }, { talk: 'busker' }] as Effect[]);
    for (let i = 0; i < 20 && game.session.state.cue; i++) game.session.dispatch({ type: 'skip' });
    game.session.dispatch({ type: 'activate', hotspot: 'busker' });
    for (let i = 0; i < 200 && game.session.state.talking === undefined; i++) await game.run(50);
    await vi.advanceTimersByTimeAsync(0);
    [...game.container.querySelectorAll<HTMLButtonElement>('.dialogue button')].find((b) => b.textContent === 'Leave')!.click();
    expect(game.session.state.talking).toBeUndefined();
    // Gone back to before it, and on again to after it: the character has forgotten nothing yet.
    await game.go('One.');
    await game.go('Answer 1.');
    expect(game.session.state.talking).toBe('busker');
    await vi.advanceTimersByTimeAsync(0);
    expect(game.turn).toHaveBeenCalledTimes(2);
    expect(game.restore.mock.calls).toEqual([['busker', 'after 0 turns']]);
  });
});
