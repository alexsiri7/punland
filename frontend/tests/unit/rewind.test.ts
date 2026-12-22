import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { newGame, type Effect } from '../../src/domain';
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

async function play() {
  const content = editedRoom('street', (room) => {
    room.onStart = [{ when: [{ not: { flag: 'met' } }], effects: scene }];
  });
  document.body.innerHTML = '<main><div id="game"></div></main>';
  const container = document.querySelector<HTMLElement>('#game')!;
  const save = vi.fn(async () => {});
  const session = new GameSession(content, newGame(content), { save });
  const renderer = new FakeRenderer();
  const turn = vi.fn(async () => null);
  await playGame(container, session, renderer, { turn }, {}, { on: () => true, set: () => {} });
  const press = async (name: RegExp) => {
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
  return { container, session, renderer, save, turn, press, speech, until, run };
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
    game.renderer.step(0);
    expect(document.querySelector<HTMLButtonElement>('.dev-steps button')!.disabled).toBe(true);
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
    await game.press(/Back/);
    expect(game.session.state.talking).toBeUndefined();
    expect(game.speech()).toBe('Four.');
    expect(game.container.querySelector<HTMLElement>('.dialogue')!.hidden).toBe(true);
    expect(game.turn.mock.calls.length).toBe(asked);
  });
});
