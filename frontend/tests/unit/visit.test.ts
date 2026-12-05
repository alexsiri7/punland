import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type Content, leave, newGame, PATROL_PACE, VISIT_AWAY_MS, VISIT_STAY_MS, visitor, visitStep } from '../../src/domain';
import { apply, isPresent } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { editedRoom } from './fixtures/content';

// Scenes spec, "Townsfolk come and go": a character with a visit walks in from its door, stays a
// while, walks back out and is away a while, and again; never while the player deals with it.

const door = { x: 100, y: 550 };
const spot = { x: 500, y: 550 };

describe('a visit (domain)', () => {
  it('is in the room as often as it stays, out of its stay and time away', () => {
    expect(visitor(spot, door, { from: door, stayMs: 3000, awayMs: 1000 }, 0).phase).toBe('here');
    expect(visitor(spot, door, { from: door, stayMs: 3000, awayMs: 1000 }, 0.74).phase).toBe('here');
    expect(visitor(spot, door, { from: door, stayMs: 3000, awayMs: 1000 }, 0.76).phase).toBe('away');
    expect(visitor(spot, door, { from: door, stayMs: 3000, awayMs: 1000 }, 0.5).left).toBe(1000);
    expect(visitor(spot, door, { from: door, stayMs: 3000, awayMs: 1000 }, 0.875).left).toBe(500);
  });

  it('stays VISIT_STAY_MS and is away VISIT_AWAY_MS when its visit does not say', () => {
    expect(visitor(spot, door, { from: door }, 0).left).toBe(VISIT_STAY_MS);
    expect(visitor(spot, door, { from: door }, 0.999_999).phase).toBe('away');
    expect(visitor(spot, door, { from: door }, VISIT_STAY_MS / (VISIT_STAY_MS + VISIT_AWAY_MS)).left).toBe(VISIT_AWAY_MS);
  });

  it('walks out to its door once its stay is over, is away, then walks back in', () => {
    let v = visitor(spot, door, { from: door, stayMs: 1000, awayMs: 2000 }, 0);
    v = visitStep(v, 999);
    expect(v.phase).toBe('here');
    v = visitStep(v, 2);
    expect(v.phase).toBe('going');
    v = visitStep(v, 1000);
    expect(v.phase).toBe('going');
    expect(v.at.x).toBeCloseTo(500 - PATROL_PACE, 5);
    v = visitStep(v, (400 / PATROL_PACE) * 1000);
    expect(v).toMatchObject({ phase: 'away', left: 2000, at: door });
    v = visitStep(v, 2001);
    expect(v).toMatchObject({ phase: 'coming', at: door });
    v = visitStep(v, (400 / PATROL_PACE) * 1000 + 1);
    expect(v).toMatchObject({ phase: 'here', left: 1000, at: spot });
  });

  it('leaves from wherever it is, on its rounds', () => {
    const v = leave(visitor(spot, door, { from: door }, 0), { x: 300, y: 560 });
    expect(v).toMatchObject({ phase: 'going', at: { x: 300, y: 560 }, route: [door] });
  });
});

/** The fixture with the busker in the pub coming in from the pub's left, staying 2 s and away 3 s. */
const visiting: Content = editedRoom('pub', (room) => {
  const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
  busker.target.visit = { from: { x: 100, y: 520 }, stayMs: 2000, awayMs: 3000 };
  busker.interactions.unshift({ verb: 'talk', effects: [{ talk: 'busker' }] });
});
const inPub = () => ({ ...newGame(visiting), room: 'pub', at: { x: 300, y: 550 } });
const busker = () => visiting.rooms.pub!.hotspots.find((h) => h.id === 'busker')!;

describe('a visit (rules)', () => {
  it('hides the hotspot of a character that leaves, and shows it as it comes back', () => {
    const gone = apply(visiting, inPub(), { type: 'visit', hotspot: 'busker', here: false });
    expect(isPresent(visiting, gone.state, busker())).toBe(false);
    expect(gone.events).toContainEqual({ type: 'hotspotHidden', hotspot: 'busker' });
    expect(apply(visiting, gone.state, { type: 'activate', hotspot: 'busker' }).state.walk).toBeNull();
    const back = apply(visiting, gone.state, { type: 'visit', hotspot: 'busker', here: true });
    expect(isPresent(visiting, back.state, busker())).toBe(true);
    expect(back.events).toContainEqual({ type: 'hotspotShown', hotspot: 'busker' });
  });

  it('takes no visit for a hotspot without one', () => {
    const { state, events } = apply(visiting, inPub(), { type: 'visit', hotspot: 'bartender', here: false });
    expect(state.away).toBeUndefined();
    expect(events).toEqual([]);
  });

  it('forgets who was away when the player goes to another room', () => {
    const gone = apply(visiting, inPub(), { type: 'visit', hotspot: 'busker', here: false }).state;
    const door = visiting.rooms.pub!.hotspots.find((h) => h.interactions.some((i) => i.effects.some((e) => 'goTo' in e)))!;
    let state = apply(visiting, gone, { type: 'activate', hotspot: door.id }).state;
    while (state.walk) state = apply(visiting, state, { type: 'tick', dtMs: 100 }).state;
    expect(state.room).not.toBe('pub');
    expect(state.away).toBeUndefined();
  });
});

describe('a visit (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.restoreAllMocks();
    vi.useRealTimers();
  });

  async function start(roll: number) {
    vi.useFakeTimers();
    vi.spyOn(Math, 'random').mockReturnValue(roll);
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(visiting, inPub(), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }

  const visible = () =>
    renderer.calls.flatMap((c) => (c.method === 'setVisible' && c.hotspot === 'busker' ? [c.visible] : []));
  const moves = () => renderer.calls.flatMap((c) => (c.method === 'moveEntity' && c.hotspot === 'busker' ? [c] : []));
  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  it('starts some townsfolk away, gone before the room is seen, and walks them in later', async () => {
    // Rolled 0.9 of its 5 s round: away, with 0.5 s of it left.
    await start(0.9);
    expect(game.isPresent(busker())).toBe(false);
    expect(visible()).toEqual([false]);
    await frames(600);
    expect(game.isPresent(busker())).toBe(true);
    expect(visible()).toEqual([false, true]);
    expect(moves()[0]!.to).toEqual({ x: 100, y: 520 });
    await frames((300 / PATROL_PACE) * 1000 + 200);
    expect(moves().at(-1)!.to).toEqual({ x: 400, y: 520 });
  });

  it('walks a character out once its stay is over, and it is gone', async () => {
    await start(0);
    expect(game.isPresent(busker())).toBe(true);
    await frames(2100);
    expect(moves().at(-1)!.to.x).toBeLessThan(400);
    await frames((300 / PATROL_PACE) * 1000);
    expect(game.isPresent(busker())).toBe(false);
    expect(visible()).toEqual([false]);
  });

  it('never leaves while the player is talking with it', async () => {
    await start(0);
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    while (game.state.walk) await frames(100);
    expect(game.state.talking).toBe('busker');
    await frames(6000);
    expect(game.isPresent(busker())).toBe(true);
    expect(moves()).toEqual([]);
  });
});
