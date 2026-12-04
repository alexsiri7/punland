import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { ONCE_MS } from '../../src/app/animation';
import { BUSY_EVERY_MS, LINGER_MS } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import {
  type Content,
  type FloorPoint,
  insidePolygon,
  newGame,
  PATROL_PACE,
  PATROL_PAUSE_MS,
  patroller,
  patrolStep,
} from '../../src/domain';
import { apply } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { editedRoom } from './fixtures/content';

// Scenes spec, "Characters walk their rounds": a character with a patrol walks it, round the
// floor's dents, and stops, turns to the player and waits while the player deals with it.

/** A floor with a dent cut into its front edge, from x 400 to 600 down to y 520 (a table). */
const dented: FloorPoint[] = [
  { x: 0, y: 500 },
  { x: 1000, y: 500 },
  { x: 1000, y: 600 },
  { x: 600, y: 600 },
  { x: 600, y: 520 },
  { x: 400, y: 520 },
  { x: 400, y: 600 },
  { x: 0, y: 600 },
];

/** Every point the patroller is at, stepping `ms` at a time for `totalMs`. */
function trail(start: ReturnType<typeof patroller>, totalMs: number, ms = 50): FloorPoint[] {
  const points: FloorPoint[] = [];
  let p = start;
  for (let t = 0; t < totalMs; t += ms) {
    p = patrolStep(p, ms).patroller;
    points.push(p.at);
  }
  return points;
}

describe('a patrol (domain)', () => {
  it('stands for a pause, then walks to each point in turn and back to where it stood, and again', () => {
    const start = patroller({ x: 100, y: 550 }, { path: [{ x: 300, y: 550 }], pauseMs: 1000 }, dented);
    let p = patrolStep(start, 999);
    expect(p.walking).toBe(false);
    expect(p.patroller.at).toEqual({ x: 100, y: 550 });
    p = patrolStep(p.patroller, 1 + 1000);
    expect(p.walking).toBe(true);
    expect(p.patroller.at.x).toBeCloseTo(100 + PATROL_PACE, 5);
    // 200 px away: there after 200 / PACE seconds, standing for its pause.
    p = patrolStep(start, 1000 + (200 / PATROL_PACE) * 1000 + 10);
    expect(p.patroller.at).toEqual({ x: 300, y: 550 });
    expect(p.walking).toBe(false);
    // Back where it started after the pause and the walk back.
    p = patrolStep(p.patroller, 990 + (200 / PATROL_PACE) * 1000 + 10);
    expect(p.patroller.at).toEqual({ x: 100, y: 550 });
    expect(p.walking).toBe(false);
  });

  it('waits PATROL_PAUSE_MS at each point when the patrol does not say', () => {
    const start = patroller({ x: 100, y: 550 }, { path: [{ x: 300, y: 550 }] }, dented);
    expect(patrolStep(start, PATROL_PAUSE_MS - 1).walking).toBe(false);
    expect(patrolStep(start, PATROL_PAUSE_MS + 1).walking).toBe(true);
  });

  it('walks round a dent in the floor, never off it', () => {
    const start = patroller({ x: 300, y: 580 }, { path: [{ x: 700, y: 580 }], pauseMs: 0 }, dented);
    const points = trail(start, 20_000);
    expect(points.some((p) => p.x > 650)).toBe(true);
    // Sampled finely: every point of the way is on the floor (on an edge counts).
    for (const p of points) {
      const nudged = { x: p.x, y: Math.min(p.y, 599.999) };
      const onEdge = Math.abs(p.y - 520) < 1e-6 || Math.abs(p.x - 400) < 1e-6 || Math.abs(p.x - 600) < 1e-6;
      expect(onEdge || insidePolygon(nudged, dented)).toBe(true);
    }
    expect(points.every((p) => !(p.x > 400.001 && p.x < 599.999 && p.y > 520.001))).toBe(true);
  });

  it('goes straight to and from a point off the walkable floor, behind a counter', () => {
    const start = patroller({ x: 300, y: 580 }, { path: [{ x: 500, y: 450 }], pauseMs: 0 }, dented);
    expect(start.route).toEqual([{ x: 500, y: 450 }, { x: 300, y: 580 }]);
  });

  it('stands still when its points are where it stands', () => {
    const start = patroller({ x: 100, y: 550 }, { path: [{ x: 100, y: 550 }], pauseMs: 0 }, dented);
    expect(patrolStep(start, 10_000)).toEqual({ patroller: start, walking: false });
  });
});

/** The fixture with the busker in the pub walking from x 400 to x 800 and back, pausing a second. */
const walking: Content = editedRoom('pub', (room) => {
  const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
  busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 1000 };
  busker.interactions.unshift({ verb: 'talk', effects: [{ talk: 'busker' }] });
});
const inPub = () => ({ ...newGame(walking), room: 'pub', at: { x: 300, y: 550 } });

describe('a patrol (rules)', () => {
  it('walks the player up beside a character on its rounds, where it is now', () => {
    const { state } = apply(walking, inPub(), { type: 'activate', hotspot: 'busker', near: { x: 650, y: 520 } });
    expect(state.walk?.then).toEqual({ hotspot: 'busker', item: null });
    // 100 scene px from it, on the player's side, on the floor.
    expect(state.walk!.target.x).toBeLessThan(650);
    expect(state.walk!.target.x).toBeGreaterThan(520);
  });

  it('walks to the walk-to point of a character with no patrol, wherever the app says it is', () => {
    const { state } = apply(walking, inPub(), { type: 'activate', hotspot: 'bartender', near: { x: 100, y: 520 } });
    expect(state.walk?.target).toEqual({ x: 700, y: 550 });
  });

  it('does not walk the player round where a character on its rounds started', () => {
    const at = { ...inPub(), at: { x: 300, y: 520 } };
    const { state } = apply(walking, at, { type: 'walk', to: { x: 500, y: 520 } });
    expect(state.walk?.target).toEqual({ x: 500, y: 520 });
  });
});

describe('a patrol (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(content: Content = walking) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(content, inPub(), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }

  const moves = () =>
    renderer.calls.flatMap((c) => (c.method === 'moveEntity' && c.hotspot === 'busker' ? [c] : []));
  const clips = () => renderer.calls.flatMap((c) => (c.method === 'play' && c.who === 'busker' ? [c.clip] : []));
  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  it('walks the character round its patrol, playing walk, and idle at each point', async () => {
    await start();
    await frames(900);
    expect(moves()).toEqual([]);
    await frames(1000);
    expect(moves().length).toBeGreaterThan(0);
    expect(clips()).toEqual(['walk']);
    const last = moves().at(-1)!;
    expect(last.ms).toBe(0);
    expect(last.to.x).toBeGreaterThan(400);
    // 400 px at PATROL_PACE, then it stands at the point.
    await frames((400 / PATROL_PACE) * 1000);
    expect(moves().at(-1)!.to).toEqual({ x: 800, y: 520 });
    expect(clips()).toEqual(['walk', 'idle']);
  });

  it('stops and turns to the player when activated, the player walks up to where it stopped, and it walks on after', async () => {
    await start();
    await frames(2000);
    const stoppedAt = moves().at(-1)!.to;
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    expect(game.state.walk?.target.x).toBeLessThan(stoppedAt.x);
    expect(game.state.walk?.target.x).toBeGreaterThan(stoppedAt.x - 101);
    const before = moves().length;
    await frames(100);
    expect(moves().length).toBe(before);
    expect(clips()).toEqual(['walk', 'idle']);
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'busker', toward: 'player' });
    // In the conversation it stays where it is, talking.
    while (game.state.walk) await frames(100);
    expect(game.state.talking).toBe('busker');
    expect(clips()).toEqual(['walk', 'idle', 'talk']);
    await frames(5000);
    expect(moves().length).toBe(before);
    expect(clips().at(-1)).toBe('talk');
    // Once the player leaves, it lingers a moment, then walks on.
    game.dispatch({ type: 'leave' });
    await frames(LINGER_MS - 200);
    expect(moves().length).toBe(before);
    await frames(400);
    expect(moves().length).toBeGreaterThan(before);
    expect(clips().at(-1)).toBe('walk');
  });

  it('busies itself at each point with its patrol\'s clip, idle in between, and stops it when gone to', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 3000, clip: 'use' };
    }));
    // At home first, it goes at it straight away, then idles, then again.
    await frames(100);
    expect(clips()).toEqual(['use']);
    await frames(ONCE_MS + 100);
    expect(clips()).toEqual(['use', 'idle']);
    await frames(BUSY_EVERY_MS - ONCE_MS - 100);
    expect(clips()).toEqual(['use', 'idle', 'use']);
    // Gone to, it stops its work and idles at once.
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await frames(100);
    expect(clips().slice(0, 4)).toEqual(['use', 'idle', 'use', 'idle']);
  });

  it('gives the hotspot to activate where its character is now', async () => {
    await start();
    expect(game.locate('busker')).toEqual({ x: 400, y: 520 });
    expect(game.locate('bartender')).toBeNull();
    await frames(2000);
    expect(game.locate('busker')!.x).toBeGreaterThan(400);
  });
});
