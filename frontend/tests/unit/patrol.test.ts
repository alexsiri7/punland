import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { ONCE_MS } from '../../src/app/animation';
import { BUSY_EVERY_MS, ENTRY_STAGGER_MS, GESTURE_EVERY_MS, LINGER_MS, patrols } from '../../src/app/patrol';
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
  patrolStop,
} from '../../src/domain';
import { apply, CHAT_DISTANCE } from '../../src/rules';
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
    expect(patrolStep(start, 10_000)).toEqual({ patroller: start, walking: false, arrived: [] });
  });

  it('reports the points it reaches, in order, and the point it stands at', () => {
    const start = patroller(
      { x: 100, y: 550 },
      { path: [{ at: { x: 300, y: 550 }, clip: 'pickup' }, { x: 500, y: 550 }], pauseMs: 0 },
      dented,
    );
    expect(start.point).toBe(0);
    // Out to x 500 and back is 800 px: once round and on to its first point again.
    const step = patrolStep(start, ((800 + 200) / PATROL_PACE) * 1000 + 10);
    expect(step.arrived).toEqual([1, 2, 0, 1]);
    expect(step.patroller.point).toBe(1);
  });

  it('takes a bare point as a stop that does nothing of its own', () => {
    expect(patrolStop({ x: 1, y: 2 })).toEqual({ at: { x: 1, y: 2 } });
    expect(patrolStop({ at: { x: 1, y: 2 }, putAway: true })).toEqual({ at: { x: 1, y: 2 }, putAway: true });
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
    // CHAT_DISTANCE from it, on the player's side, on the floor.
    expect(state.walk!.target.x).toBeLessThan(650);
    expect(state.walk!.target.x).toBeGreaterThan(650 - CHAT_DISTANCE.scene - 30);
  });

  it('talks from where the player stands when they are already next to it, not from across the room', () => {
    // Owner 2026-12-12: clicking Dolly Partridge from next to her walked Paws across the pub.
    const near = { x: 300 + 1.2 * CHAT_DISTANCE.scene, y: 550 };
    const { state } = apply(walking, inPub(), { type: 'activate', hotspot: 'busker', near });
    expect(state.walk?.then).toEqual({ hotspot: 'busker', item: null });
    expect(state.walk!.target).toEqual({ x: 300, y: 550 });
  });

  it('walks to the walk-to point of a character with no patrol, wherever the app says it is', () => {
    const { state } = apply(walking, inPub(), { type: 'activate', hotspot: 'bartender', near: { x: 100, y: 520 } });
    // Its own walk-to point's side, at talking distance from where it stands (CHAT_DISTANCE), not by `near`.
    const bartender = walking.rooms.pub!.hotspots.find((h) => h.id === 'bartender')!;
    const at = (bartender.target as { at: FloorPoint }).at;
    const target = state.walk!.target;
    expect(Math.hypot(target.x - at.x, target.y - at.y)).toBeCloseTo(CHAT_DISTANCE.scene, 0);
    expect(Math.sign(target.y - at.y)).toBe(Math.sign(bartender.walkTo.y - at.y));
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
    vi.restoreAllMocks();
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

  /** Steps until the busker stands at the point at `x`, and a frame more. */
  async function arrive(x: number) {
    while (moves().at(-1)?.to.x !== x) await frames(100);
    await frames(100);
  }

  // Alex 2026-12-09: walked in on, characters on their rounds stood still for a whole pause first.
  it('walked in on, it turns the way it goes and sets off within moments, without busying itself first', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 8000, clip: 'use' };
    }));
    await frames(100);
    // Turned to the first corner of its way (round the bartender), to its right.
    const turned = renderer.calls.flatMap((c) => (c.method === 'turnToward' && c.hotspot === 'busker' && c.toward !== 'camera' ? [c.toward] : []));
    expect(turned).toHaveLength(1);
    expect(turned[0]!.x).toBeGreaterThan(400);
    await frames(Math.max(...ENTRY_STAGGER_MS));
    expect(moves().length).toBeGreaterThan(0);
    expect(clips()).toEqual(['walk']);
  });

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

  // Alex 2026-12-10: picking the beet cop's keys, the cop turned round to look at the cat.
  describe('picking its pocket', () => {
    const pocket = (effects: object[]) =>
      editedRoom('pub', (room) => {
        const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
        busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 1000 };
        busker.interactions.unshift({ verb: 'pickup', effects });
      });
    const atPlayer = () =>
      renderer.calls.filter(
        (c) => (c.method === 'face' || c.method === 'glance') && c.hotspot === 'busker' && c.toward === 'player',
      );

    it('it stops but neither turns nor glances at the player coming up behind it', async () => {
      await start(pocket([{ say: 'Got it.' }]));
      await frames(2000);
      game.dispatch({ type: 'activate', hotspot: 'busker' });
      const before = moves().length;
      await frames(300);
      expect(moves().length).toBe(before);
      while (game.state.walk) await frames(100);
      await frames(500);
      expect(atPlayer()).toEqual([]);
    });

    it('a cutscene that turns it away keeps it looking there till its lines are over, then it walks on', async () => {
      await start(pocket([{ face: { x: 900, y: 520 }, by: 'busker' }, { say: 'And then what, sir?', by: 'busker' }, { wait: 500 }]));
      await frames(2000);
      game.dispatch({ type: 'activate', hotspot: 'busker' });
      while (game.state.walk) await frames(100);
      expect(renderer.calls).toContainEqual({ method: 'setFacing', hotspot: 'busker', toward: { x: 900, y: 520 } });
      const before = moves().length;
      await frames(1000);
      expect(moves().length).toBe(before);
      expect(atPlayer()).toEqual([]);
      // Over: back to where it looked, and on with its rounds.
      await frames(LINGER_MS + 4000);
      expect(renderer.calls).toContainEqual({ method: 'setFacing', hotspot: 'busker', toward: null });
      expect(moves().length).toBeGreaterThan(before);
    });
  });

  it('stops and turns to the player when activated, the player walks up to where it stopped, and it walks on after', async () => {
    await start();
    await frames(2000);
    const stoppedAt = moves().at(-1)!.to;
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    expect(game.state.walk?.target.x).toBeLessThan(stoppedAt.x);
    expect(game.state.walk?.target.x).toBeGreaterThan(stoppedAt.x - CHAT_DISTANCE.scene - 1);
    const before = moves().length;
    await frames(100);
    expect(moves().length).toBe(before);
    expect(clips()).toEqual(['walk', 'idle']);
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'busker', toward: 'player' });
    // In the conversation it stays where it is, listening to the player (#499).
    while (game.state.walk) await frames(100);
    expect(game.state.talking).toBe('busker');
    expect(clips()).toEqual(['walk', 'idle', 'listen']);
    await frames(5000);
    expect(moves().length).toBe(before);
    expect(clips().at(-1)).toBe('listen');
    // Once the player leaves, it lingers a moment, then walks on.
    container.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    await frames(LINGER_MS - 200);
    expect(moves().length).toBe(before);
    await frames(400);
    expect(moves().length).toBeGreaterThan(before);
    expect(clips().at(-1)).toBe('walk');
  });

  it('having said a line to the player, stays turned to him until his answer is over (playtest, 2026-12-27)', async () => {
    await start(
      editedRoom('pub', (room) => {
        const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
        busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 1000 };
        busker.interactions = [
          { verb: 'look', effects: [{ say: 'Spare a coin for a song?', by: 'busker' }, { say: 'I only have songs myself, I am afraid.' }] },
        ];
      }),
    );
    await frames(2000);
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    while (game.state.walk) await frames(100);
    const before = moves().length;
    let answered = false;
    for (let t = 0; t < 20_000 && (!answered || container.dataset.say); t += 100) {
      if (container.dataset.say?.startsWith('I only have')) answered = true;
      expect(moves().length).toBe(before);
      await frames(100);
      await vi.advanceTimersByTimeAsync(100);
    }
    expect(answered).toBe(true);
    await frames(LINGER_MS + 1000);
    expect(moves().length).toBeGreaterThan(before);
  });

  it('busies itself at each point with its patrol\'s clip, idle in between, and stops it when gone to', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 3000, clip: 'use' };
    }));
    // Walked in on, it sets off without busying itself first; at the point it goes at it straight away, then idles, then again.
    await arrive(800);
    const at = clips().length;
    expect(clips().slice(0, at)).toEqual(['walk', 'idle', 'use']);
    await frames(ONCE_MS + 100);
    expect(clips().slice(at)).toEqual(['idle']);
    await frames(BUSY_EVERY_MS - ONCE_MS - 100);
    expect(clips().slice(at)).toEqual(['idle', 'use']);
    // Gone to, it stops its work and idles at once.
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await frames(100);
    expect(clips().slice(at)).toEqual(['idle', 'use', 'idle']);
  });

  // Scenes spec, "Stops on the rounds", scenario "A clip for each stop".
  it('A clip for each stop: plays the stop\'s own clip there instead of the patrol\'s', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ at: { x: 800, y: 520 }, clip: 'pickup' }], pauseMs: 3000, clip: 'use' };
    }));
    await frames(100);
    expect(clips()).toEqual([]);
    await arrive(800);
    expect(clips().slice(-2)).toEqual(['idle', 'pickup']);
    expect(clips().filter((c) => c === 'pickup')).toHaveLength(1);
    // Back home, the patrol's clip again.
    while (moves().at(-1)?.to.x !== 400) await frames(100);
    await frames(100);
    expect(clips().at(-1)).toBe('use');
  });

  // Scenes spec, "Stops on the rounds" (schema 1.38): a loop kept the whole stop, a gesture with the upper body, and where it faces.
  it('Leaning at a stop: plays a loop the whole time it stands there, turned where the stop faces', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ at: { x: 800, y: 520 }, clip: 'lean', faces: { x: 800, y: 480 } }], pauseMs: 3000 };
    }));
    while (moves().at(-1)?.to.x !== 800) await frames(100);
    await frames(100);
    expect(clips().slice(-2)).toEqual(['idle', 'lean']);
    expect(renderer.calls).toContainEqual({ method: 'turnToward', hotspot: 'busker', toward: { x: 800, y: 480 } });
    // Kept, not played again and again nor idled between goes.
    await frames(BUSY_EVERY_MS * 1.5);
    expect(clips().slice(-2)).toEqual(['idle', 'lean']);
    // Walking on, it walks.
    while (moves().at(-1)?.to.x === 800) await frames(100);
    expect(clips().at(-1)).toBe('walk');
  });

  it('A gesture at a stop: plays it with the upper body now and then, turned to the back of the room by default', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 8000, clip: 'bored' };
    }));
    const gestures = () => renderer.calls.flatMap((c) => (c.method === 'gesture' && c.who === 'busker' ? [c.clip] : []));
    await arrive(800);
    expect(gestures()).toEqual(['bored']);
    expect(clips()).toEqual(['walk', 'idle']);
    expect(renderer.calls).toContainEqual({ method: 'turn', hotspot: 'busker', yaw: Math.PI });
    await frames(GESTURE_EVERY_MS);
    expect(gestures()).toEqual(['bored', 'bored']);
  });

  const holds = () =>
    renderer.calls.flatMap((c) => (c.method === 'hold' && c.who === 'busker' ? [c.model] : []));
  const carrying = editedRoom('pub', (room) => {
    const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
    busker.target.patrol = {
      path: [{ at: { x: 800, y: 520 }, hold: 'flyer' }, { at: { x: 600, y: 540 }, putAway: true }],
      pauseMs: 1000,
    };
  });

  // Scenes spec, "Stops on the rounds", scenario "Carrying something on the rounds".
  it('Carrying something on the rounds: picks it up at one stop and puts it down at a later one', async () => {
    await start(carrying);
    await frames(2000);
    expect(holds()).toEqual([]);
    while (moves().at(-1)?.to.x !== 800) await frames(100);
    expect(holds()).toEqual(['object/flyer']);
    while (moves().at(-1)?.to.x !== 600) await frames(100);
    expect(holds()).toEqual(['object/flyer', null]);
    // Home again puts nothing away; the next lap picks it up again.
    while (moves().at(-1)?.to.x !== 400) await frames(100);
    expect(holds()).toEqual(['object/flyer', null]);
    while (moves().at(-1)?.to.x !== 800) await frames(100);
    expect(holds()).toEqual(['object/flyer', null, 'object/flyer']);
  });

  it('leaves what a cutscene took from its hands to the story: its rounds put nothing away', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = {
        path: [{ at: { x: 800, y: 520 }, hold: 'flyer' }, { at: { x: 600, y: 540 }, putAway: true }],
        pauseMs: 1000,
      };
      const bar = room.hotspots.find((h: { id: string }) => h.id === 'bar');
      bar.interactions.unshift({ verb: 'look', effects: [{ putAway: true, by: 'busker' }] });
    }));
    while (moves().at(-1)?.to.x !== 800) await frames(100);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    while (game.state.walk) await frames(100);
    expect(holds()).toEqual(['object/flyer', null]);
    while (moves().at(-1)?.to.x !== 600) await frames(100);
    await frames(100);
    expect(holds()).toEqual(['object/flyer', null]);
  });

  it('leaves a prop a cutscene put in its hands: its rounds take nothing over it', async () => {
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ at: { x: 800, y: 520 } }, { at: { x: 600, y: 540 }, hold: 'flyer' }], pauseMs: 1000 };
      const bar = room.hotspots.find((h: { id: string }) => h.id === 'bar');
      bar.interactions.unshift({ verb: 'look', effects: [{ hold: 'flyer', by: 'busker' }] });
    }));
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    while (game.state.walk) await frames(100);
    expect(holds()).toEqual(['object/flyer']);
    while (moves().at(-1)?.to.x !== 600) await frames(100);
    await frames(100);
    expect(holds()).toEqual(['object/flyer']);
  });

  it('puts down what it carries when it walks out of the room', async () => {
    vi.spyOn(Math, 'random').mockReturnValue(0);
    await start(editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ at: { x: 600, y: 520 }, hold: 'flyer' }], pauseMs: 500 };
      busker.target.visit = { from: { x: 100, y: 520 }, stayMs: 5000, awayMs: 100_000 };
    }));
    while (holds().length === 0) await frames(100);
    expect(holds()).toEqual(['object/flyer']);
    while (!game.state.away?.includes('busker')) await frames(100);
    expect(holds()).toEqual(['object/flyer', null]);
  });

  it('gives the hotspot to activate where its character is now', async () => {
    await start();
    expect(game.locate('busker')).toEqual({ x: 400, y: 520 });
    expect(game.locate('bartender')).toBeNull();
    await frames(2000);
    expect(game.locate('busker')!.x).toBeGreaterThan(400);
  });

  it('reports moving patrollers while walking a leg and excludes them while paused or hovered (#596)', async () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.push({
        id: 'busker',
        name: 'Busker',
        verb: 'Talk to',
        target: { entity: 'bartender', at: { x: 400, y: 520 }, patrol: { path: [{ x: 600, y: 520 }], pauseMs: 1000 } },
        walkTo: { x: 350, y: 550 },
        interactions: [{ verb: 'talk', effects: [{ talk: 'bartender' }] }],
      });
    });
    const session = new GameSession(given, newGame(given), { save: async () => {} });
    const fake = new FakeRenderer();
    const p = patrols(session, fake);
    p.shown();
    // Initially paused at the starting stop.
    expect(p.moving().has('busker')).toBe(false);
    // Once the pause expires, busker walks a leg and is reported as moving.
    p.frame(1500);
    expect(p.moving().has('busker')).toBe(true);
    // Hovering busker on its own body stops it for the player.
    p.hovered('busker');
    expect(p.moving().has('busker')).toBe(false);
  });
});
