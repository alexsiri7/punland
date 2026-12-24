import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type Content, DOOR_MS, type GameState, newGame } from '../../src/domain';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { edited } from './fixtures/content';

// Scenes spec, "Doors" (#503, schema 1.40): a door hotspot opens as the player or a character
// goes through it; exits by a door walk through it first, `goTo` comes in by one (`via`), and
// `enter`, `exit`, a visit's and a placement's `via` bring characters in and out by one.

type Json = Record<string, any>;
/** The fixture with doors: the pub's and the street's, the street's leading in by the pub's. */
const withDoors = (edit: (pub: Json) => void = () => {}): Content =>
  edited({
    'rooms/pub': (room) => {
      room.hotspots.find((h: Json) => h.id === 'door').door = true;
      edit(room);
    },
    'rooms/street': (room) => {
      const door = room.hotspots.find((h: Json) => h.id === 'door');
      door.door = true;
      door.interactions[0].effects = [{ goTo: 'pub', via: 'door' }];
    },
  });
const barDoes = (effects: unknown[]) => withDoors((room) => room.hotspots.find((h: Json) => h.id === 'bar').interactions.unshift({ verb: 'look', effects }));
const inPub = (given: Content): GameState => ({ ...newGame(given), room: 'pub', at: { x: 800, y: 550 } });
function run(given: Content, state: GameState, command: Command, until = (s: GameState) => !s.walk && !s.cue): { state: GameState; events: GameEvent[] } {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && !until(step.state); i++) {
    step = apply(given, step.state, { type: 'tick', dtMs: 100 });
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}
const through = (events: GameEvent[]) => events.filter((e) => e.type === 'wentThrough');

describe('doors (rules)', () => {
  it('walks the player out through a door before the room changes, and in through one by a via', () => {
    const given = withDoors();
    const at = run(given, inPub(given), { type: 'activate', hotspot: 'door' }, (s) => !s.walk);
    expect(through(at.events)).toEqual([{ type: 'wentThrough', who: 'player', door: 'door', way: 'out', front: { x: 100, y: 550 } }]);
    expect(at.state.room).toBe('pub');
    expect(at.state.cue?.ms).toBe(DOOR_MS);
    const out = run(given, at.state, { type: 'tick', dtMs: DOOR_MS });
    expect(out.state.room).toBe('street');
    // And back in by the street's door, which comes in by the pub's: at its front.
    const back = run(given, { ...out.state, at: { x: 500, y: 550 } }, { type: 'activate', hotspot: 'door' });
    expect(back.state.room).toBe('pub');
    expect(back.state.at).toEqual({ x: 100, y: 550 });
    expect(through(back.events)).toEqual([
      { type: 'wentThrough', who: 'player', door: 'door', way: 'out', front: { x: 500, y: 550 } },
      { type: 'wentThrough', who: 'player', door: 'door', way: 'in', front: { x: 100, y: 550 } },
    ]);
  });

  it('a double-click out of the room goes at once, not through the door', () => {
    const given = withDoors();
    const out = apply(given, inPub(given), { type: 'activate', hotspot: 'door', run: true });
    expect(out.state.room).toBe('street');
    expect(through(out.events)).toEqual([]);
  });

  it('exit: a character walks to the door and out through it, away for the visit; the rest waits for it', () => {
    const given = barDoes([{ exit: 'busker', via: 'door' }, { say: 'Gone.' }]);
    const first = run(given, inPub(given), { type: 'activate', hotspot: 'bar' }, (s) => !s.walk);
    const events = first.events;
    const moved = events.find((e) => e.type === 'entityMoved');
    expect(moved).toMatchObject({ hotspot: 'busker', to: { x: 100, y: 550 } });
    expect(through(events)).toEqual([{ type: 'wentThrough', who: 'busker', door: 'door', way: 'out', front: { x: 100, y: 550 } }]);
    expect(events).toContainEqual({ type: 'hotspotHidden', hotspot: 'busker' });
    expect(first.state.away).toEqual(['busker']);
    expect(first.state.placed['pub/busker']).toBeUndefined();
    expect(first.state.cue?.ms).toBe(DOOR_MS + (moved as { ms: number }).ms);
    expect(events.some((e) => e.type === 'said')).toBe(false);
    // Gone, it doesn't go again.
    const again = run(given, { ...first.state, cue: null }, { type: 'activate', hotspot: 'bar' }, (s) => !s.walk);
    expect(through(again.events)).toEqual([]);
  });

  it('enter: a character away walks in through the door to where it is placed', () => {
    const given = barDoes([{ enter: 'busker', via: 'door' }]);
    const { events, state } = run(given, { ...inPub(given), away: ['busker'] }, { type: 'activate', hotspot: 'bar' }, (s) => !s.walk);
    expect(through(events)).toEqual([{ type: 'wentThrough', who: 'busker', door: 'door', way: 'in', front: { x: 100, y: 550 } }]);
    expect(events.find((e) => e.type === 'entityMoved')).toMatchObject({ hotspot: 'busker', from: { x: 100, y: 550 }, to: { x: 400, y: 520 } });
    expect(events).toContainEqual({ type: 'hotspotShown', hotspot: 'busker' });
    expect(state.away).toBeUndefined();
    // One whose presentWhen doesn't hold doesn't come.
    const absent = edited({
      'rooms/pub': (room) => {
        room.hotspots.find((h: Json) => h.id === 'door').door = true;
        room.hotspots.find((h: Json) => h.id === 'busker').presentWhen = [{ flag: 'never' }];
        room.hotspots.find((h: Json) => h.id === 'bar').interactions.unshift({ verb: 'look', effects: [{ enter: 'busker', via: 'door' }] });
      },
    });
    expect(through(run(absent, inPub(absent), { type: 'activate', hotspot: 'bar' }, (s) => !s.walk).events)).toEqual([]);
  });
});

describe('doors (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(given: Content, state = inPub(given)) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, state, { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }
  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }
  const throughs = () => renderer.calls.flatMap((c) => (c.method === 'through' ? [c] : []));

  it('draws the player going out through the door, and in through the next room’s', async () => {
    const given = withDoors();
    await start(given, { ...inPub(given), at: { x: 100, y: 550 } });
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await frames(200);
    expect(throughs()).toEqual([{ method: 'through', who: 'player', door: 'door', way: 'out', path: [], doorMs: DOOR_MS }]);
    expect(game.state.room).toBe('pub');
    await frames(DOOR_MS + 200);
    expect(game.state.room).toBe('street');
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await frames(6000);
    expect(game.state.room).toBe('pub');
    const shows = renderer.calls.filter((c) => c.method === 'show').length;
    expect(shows).toBe(3);
    expect(throughs().at(-1)).toEqual({ method: 'through', who: 'player', door: 'door', way: 'in', path: [{ x: 100, y: 550 }, { x: 100, y: 550 }], doorMs: DOOR_MS });
  });

  it("draws an exit's character walking to the door, then out through it", async () => {
    const given = barDoes([{ exit: 'busker', via: 'door' }]);
    await start(given, { ...inPub(given), at: { x: 800, y: 550 } });
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await frames(200);
    const calls = renderer.calls.filter((c) => (c.method === 'moveEntity' || c.method === 'through') && (c as { hotspot?: string; who?: string }).hotspot !== 'player');
    expect(calls.map((c) => c.method)).toEqual(['moveEntity', 'through']);
    expect(throughs()).toContainEqual({ method: 'through', who: 'busker', door: 'door', way: 'out', path: [], doorMs: DOOR_MS });
  });

  it('a character placed with a door comes in through it as its presentWhen comes to hold, and goes out by it', async () => {
    const given = withDoors((room) => {
      const busker = room.hotspots.find((h: Json) => h.id === 'busker');
      busker.target.via = 'door';
      busker.presentWhen = [{ flag: 'busking' }];
      room.hotspots.find((h: Json) => h.id === 'bar').interactions.unshift(
        { verb: 'look', when: [{ not: { flag: 'busking' } }], effects: [{ set: 'busking', to: true }] },
        { verb: 'look', effects: [{ set: 'busking', to: false }] },
      );
    });
    await start(given);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await frames(300);
    expect(throughs()).toEqual([{ method: 'through', who: 'busker', door: 'door', way: 'in', path: [{ x: 100, y: 550 }, { x: 400, y: 520 }], doorMs: DOOR_MS }]);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await frames(300);
    expect(throughs().at(-1)).toEqual({ method: 'through', who: 'busker', door: 'door', way: 'out', path: [{ x: 100, y: 550 }], doorMs: DOOR_MS });
  });

  it('a visitor by a door comes in through it, waits till it is through, and goes out through it', async () => {
    const given = withDoors((room) => {
      room.hotspots.find((h: Json) => h.id === 'busker').target.visit = { via: 'door', stayMs: 2000, awayMs: 10_000 };
    });
    vi.spyOn(Math, 'random').mockReturnValue(0.99);
    await start(given);
    await frames(300);
    expect(throughs()[0]).toEqual({ method: 'through', who: 'busker', door: 'door', way: 'in', path: [{ x: 100, y: 550 }], doorMs: DOOR_MS });
    const movesNow = () => renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'busker').length;
    const before = movesNow();
    await frames(DOOR_MS - 600);
    expect(movesNow()).toBe(before);
    await frames(20_000);
    expect(movesNow()).toBeGreaterThan(before);
    expect(throughs().some((c) => c.who === 'busker' && c.way === 'out')).toBe(true);
    vi.restoreAllMocks();
  });
});
