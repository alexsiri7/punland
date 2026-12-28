import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type GameState, newGame } from '../../src/domain';
import type { Renderer } from '../../src/presentation/renderer';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { content, edited } from './fixtures/content';

// Scenes spec, "Gestures and performances" (#498, schema 1.38): a `gesture` effect plays a clip once
// with the upper body, a `perform` effect a stage loop until a `perform` of null, and the player's
// `sing` plays `sing`.

type Step = { state: GameState; events: GameEvent[] };

function run(given: typeof content, state: GameState, command: Command): Step {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, { type: 'tick', dtMs: 100 });
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}

const barDoes = (effects: unknown[]) =>
  edited({
    'rooms/pub': (room) =>
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({ verb: 'look', effects }),
  });

const inPub = (given = content): GameState => ({ ...newGame(given), room: 'pub', at: { x: 800, y: 550 } });
const clipEvents = (events: GameEvent[]) => events.filter((e) => e.type === 'gestured' || e.type === 'performed');

describe('gesture and perform effects (rules)', () => {
  it("gestures and performs for the player, or a character placed in the room, by its hotspot", () => {
    const given = barDoes([
      { gesture: 'shrug' },
      { gesture: 'clap', by: 'busker' },
      { perform: 'strum', by: 'busker' },
      { perform: null, by: 'busker' },
      { perform: 'sing' },
    ]);
    const { events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(clipEvents(events)).toEqual([
      { type: 'gestured', who: 'player', gesture: 'shrug' },
      { type: 'gestured', who: 'busker', gesture: 'clap' },
      { type: 'performed', who: 'busker', perform: 'strum' },
      { type: 'performed', who: 'busker', perform: null },
      { type: 'performed', who: 'player', perform: 'sing' },
    ]);
  });

  it('does nothing for a character not in the room', () => {
    const given = barDoes([{ gesture: 'nod', by: 'bartender' }]);
    const state = inPub(given);
    const away = { ...given, rooms: { ...given.rooms, pub: { ...given.rooms.pub!, hotspots: given.rooms.pub!.hotspots.filter((h) => h.id !== 'bartender') } } };
    expect(clipEvents(run(away, state, { type: 'activate', hotspot: 'bar' }).events)).toEqual([]);
  });

  it("sings a `sing`: the player performs `sing` through the song's lines, and stops after", () => {
    const given = barDoes([{ sing: 'An old one.' }, { say: 'Thanks!' }]);
    const { events } = run(given, { ...inPub(given), song: { picks: ['busker'], lines: ['a', 'b'] } }, { type: 'activate', hotspot: 'bar' });
    const order = events.flatMap((e) =>
      e.type === 'performed' ? [`perform ${e.perform}`] : e.type === 'said' ? [e.line] : [],
    );
    expect(order).toEqual(['perform sing', '"a / b"', 'perform null', 'Thanks!']);
  });
});

describe('gesture and perform effects (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(given: typeof content, extra: Partial<Renderer> = {}) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = Object.assign(new FakeRenderer(), extra);
    game = new GameSession(given, inPub(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }

  async function settle() {
    for (let i = 0; i < 400 && (game.state.walk || game.state.cue); i++) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(100);
    }
  }

  it('strums the guitar it holds while it sings', async () => {
    // Requirement: Performing (scenes spec): blind run 2026-12-28, singing with a paw off the guitar.
    await start(
      edited({
        objects: (file) => file.objects.push({ id: 'guitar', name: 'Guitar', model: 'object/guitar' }),
        'rooms/pub': (room) =>
          room.hotspots
            .find((h: { id: string }) => h.id === 'bar')
            .interactions.unshift({ verb: 'look', effects: [{ hold: 'guitar' }, { perform: 'sing' }, { wait: 2000 }] }),
      }),
      { clipTiming: () => ({ ms: 1000, contactMs: null }) },
    );
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await settle();
    expect(container.dataset.playerAnimation).toBe('strum');
  });

  it("tells the renderer a character's gestures and performances; the player's performing is played as its clip", async () => {
    const given = barDoes([
      { gesture: 'clap', by: 'busker' },
      { perform: 'strum', by: 'busker' },
      { gesture: 'wave' },
      { perform: 'sing' },
      { wait: 500 },
    ]);
    await start(given);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await settle();
    expect(renderer.calls).toContainEqual({ method: 'gesture', who: 'busker', clip: 'clap' });
    expect(renderer.calls).toContainEqual({ method: 'perform', hotspot: 'busker', clip: 'strum' });
    expect(renderer.calls).toContainEqual({ method: 'gesture', who: 'player', clip: 'wave' });
    expect(renderer.calls).not.toContainEqual(expect.objectContaining({ method: 'perform', hotspot: 'player' }));
    expect(container.dataset.playerAnimation).toBe('sing');
    // A walk stops it.
    game.dispatch({ type: 'walk', to: { x: 600, y: 560 } });
    await settle();
    expect(container.dataset.playerAnimation).toBe('idle');
  });
});
