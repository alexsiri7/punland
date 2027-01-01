import { describe, expect, it } from 'vitest';
import { followers } from '../../src/app/follow';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type Content, FOLLOW_CLEAR_M, FOLLOW_M, followSpot, type FloorPoint, type GameState, insidePolygon, isFollowing, newGame, toSave } from '../../src/domain';
import { edited, editedRoom } from './fixtures/content';
import { FakeRenderer, type RendererCall } from './fakes/renderer';

// Scenes spec: "Walking along with the player" (schema 1.112).

const HOME = { x: 6, y: -0.5 };
const apart = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);
/** A long pavement in metres, as shallow as the High Street's, where the busker walks along once asked. */
const street = (edit: (room: any) => void = () => {}): Content =>
  edited({
    'rooms/pub': (pub) => delete pub.hotspots[0].interactions[0].effects[0].at,
    'rooms/street': (room) => {
    room.start = { x: 0, z: -0.5 };
    room.walkable = [{ x: -12, z: -1.56 }, { x: 12, z: -1.56 }, { x: 12, z: 0 }, { x: -12, z: 0 }];
    room.hotspots = [
      { id: 'busker', name: 'Busker', verb: 'Talk to', target: { entity: 'busker', at: { x: HOME.x, z: HOME.y } }, walkTo: { x: 5, z: -0.5 }, interactions: [{ verb: 'look', effects: [{ say: 'He has chips.' }] }] },
      { id: 'door', name: 'Door', verb: 'Go in', target: { node: 'door' }, walkTo: { x: 9, z: -1.3 }, interactions: [{ verb: 'go', effects: [{ goTo: 'pub' }] }] },
    ];
    room.follows = [{ by: 'busker', when: [{ flag: 'asked' }] }];
    edit(room);
    },
  });
const content = street();
const asked = (at: FloorPoint) => ({ ...newGame(content), at, flags: { asked: true } }) as unknown as GameState;

type Moved = Extract<RendererCall, { method: 'moveEntity' }>;
function playing(state: GameState) {
  const game = new GameSession(content, state, { save: async () => {} });
  const renderer = new FakeRenderer();
  const along = followers(game, renderer, () => null);
  along.shown();
  const at = () => along.where('busker');
  const play = (ms: number, each: () => void = () => {}) => {
    for (let t = 0; t < ms; t += 20) {
      game.dispatch({ type: 'tick', dtMs: 20 });
      along.frame(20);
      each();
    }
  };
  const clips = () => renderer.calls.flatMap((c) => (c.method === 'play' ? [c.clip] : []));
  const steps = () => renderer.calls.filter((c): c is Moved => c.method === 'moveEntity');
  return { game, renderer, along, at, play, clips, steps };
}
const set = (game: GameSession, flags: object) => {
  (game as unknown as { current: GameState }).current = { ...game.state, flags } as GameState;
};

describe('a spot beside the player', () => {
  it('is on the floor, clear of others and of the way the player walks', () => {
    const floor = content.rooms.street!.walkable;
    const player = { x: 0, y: -0.7 };
    for (const heading of [{ x: 1, y: 0 }, { x: -1, y: 0 }, { x: 0, y: 1 }]) {
      const spot = followSpot(player, { x: heading.x, y: -0.7 + heading.y }, floor, [], heading)!;
      expect(insidePolygon(spot, floor)).toBe(true);
      const along = (spot.x - player.x) * heading.x + (spot.y - player.y) * heading.y;
      const aside = Math.abs((spot.y - player.y) * heading.x - (spot.x - player.x) * heading.y);
      expect(along <= 1e-9 || aside >= FOLLOW_CLEAR_M - 1e-9).toBe(true);
    }
    expect(apart(followSpot(player, { x: 5, y: -0.7 }, floor, [{ x: FOLLOW_M, y: -0.7 }])!, { x: FOLLOW_M, y: -0.7 })).toBeGreaterThan(0.2);
  });
});

describe('walking along with the player', () => {
  it('The fox comes along: a few steps behind, at the same pace, and stops where the player stops', () => {
    const { game, at, play, clips } = playing(asked({ x: 5, y: -0.5 }));
    game.dispatch({ type: 'walk', to: { x: -5, y: -0.8 } });
    const gaps: number[] = [];
    play(6000, () => gaps.push(apart(at()!, game.state.at)));
    // Never left behind, never on the player's heels.
    expect(Math.max(...gaps)).toBeLessThan(2.6);
    expect(Math.min(...gaps.slice(50))).toBeGreaterThan(0.9);
    play(4000);
    expect(game.state.walk).toBeNull();
    expect(apart(at()!, game.state.at)).toBeCloseTo(FOLLOW_M, 0);
    // One walk of it, not a stop and a start every few steps.
    expect(clips()).toEqual(['walk', 'idle']);
  });

  it('runs when the player runs', () => {
    const { game, at, play, clips } = playing(asked({ x: 8, y: -0.5 }));
    game.dispatch({ type: 'walk', to: { x: -8, y: -0.8 }, run: true });
    play(4000);
    expect(clips()).toContain('run');
    expect(apart(at()!, game.state.at)).toBeLessThan(3);
    play(8000);
    expect(clips().at(-1)).toBe('idle');
  });

  it('sets off from its own spot when it is asked while the player is there', () => {
    const { game, along, at, play, steps } = playing({ ...asked({ x: 5, y: -0.5 }), flags: {} } as GameState);
    play(1000);
    expect(at()).toBeNull();
    expect(steps()).toEqual([]);
    set(game, { asked: true });
    game.dispatch({ type: 'walk', to: { x: -2, y: -0.5 } });
    play(8000);
    expect(steps()[0]!.from).toEqual(HOME);
    expect(apart(at()!, game.state.at)).toBeLessThan(1.7);
    expect(along.moving()).toEqual([]);
  });

  it('is beside the player as he comes into the room', () => {
    const { at, game, steps } = playing(asked({ x: -6, y: -0.5 }));
    expect(apart(at()!, game.state.at)).toBeCloseTo(FOLLOW_M);
    expect(steps()).toHaveLength(1);
  });

  it('steps out of the way when the player turns back on him', () => {
    const { game, at, play } = playing(asked({ x: 0, y: -0.78 }));
    const side = Math.sign(at()!.x);
    game.dispatch({ type: 'walk', to: { x: side * 7, y: -0.78 } });
    const gaps: number[] = [];
    play(8000, () => gaps.push(apart(at()!, game.state.at)));
    expect(Math.min(...gaps)).toBeGreaterThan(0.4);
    expect(apart(at()!, game.state.at)).toBeLessThan(1.7);
  });

  it('stands still to be dealt with, where it is', () => {
    const { game, along, at, play } = playing(asked({ x: -6, y: -0.5 }));
    const was = { ...at()! };
    game.locate = (hotspot) => along.where(hotspot);
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    expect(game.state.walk === null || apart(game.state.walk.target, was) < 1.5).toBe(true);
    play(3000);
    expect(at()).toEqual(was);
  });

  it('walks back to its spot once it no longer follows', () => {
    const { game, at, play, steps, clips } = playing(asked({ x: 0, y: -0.5 }));
    set(game, {});
    play(12_000);
    expect(at()).toBeNull();
    expect(apart(steps().at(-1)!.to, HOME)).toBeLessThan(0.05);
    expect(clips().at(-1)).toBe('idle');
  });

  it('is the cutscene\'s to move, from where it is', async () => {
    const of = street((room) => {
      room.onStart = [{ when: [{ flag: 'cutscene' }], effects: [{ move: 'busker', to: { x: 3, z: -0.5 } }, { say: 'Over there.' }] }];
    });
    const game = new GameSession(of, asked({ x: -6, y: -0.5 }), { save: async () => {} });
    const renderer = new FakeRenderer();
    const container = document.createElement('div');
    document.body.append(container);
    await playGame(container, game, renderer, { turn: async () => ({ line: '', options: [], ended: false }) });
    const moves = () => renderer.calls.filter((c): c is Moved => c.method === 'moveEntity');
    // Wired into the game: beside the player, and walking along.
    expect(apart(moves().at(-1)!.to, game.state.at)).toBeCloseTo(FOLLOW_M);
    game.dispatch({ type: 'walk', to: { x: -2, y: -0.5 } });
    for (let i = 0; i < 100; i++) renderer.step(50);
    expect(apart(moves().at(-1)!.to, game.state.at)).toBeLessThan(1.7);
    const before = moves().length;
    const was = moves().at(-1)!.to;
    game.dispatch({ type: 'begin', reaction: 0 });
    renderer.step(50);
    expect(moves().slice(before)).toHaveLength(1);
    expect(moves()[before]).toMatchObject({ from: was, to: { x: 3, y: -0.5 } });
    // And it follows again from there, once that is over.
    for (let i = 0; i < 300; i++) renderer.step(50);
    expect(moves()[before + 1]!.from).toEqual({ x: 3, y: -0.5 });
    expect(apart(moves().at(-1)!.to, game.state.at)).toBeLessThan(1.7);
  });

  it('only for show: its save stays as it was, and nobody walks round the spot it left', () => {
    const { game, along, play, steps } = playing(asked({ x: 0, y: -0.5 }));
    const before = JSON.stringify(toSave(game.state));
    set(game, {});
    for (let i = 0; i < 100; i++) along.frame(20);
    expect(steps().length).toBeGreaterThan(50);
    set(game, { asked: true });
    expect(JSON.stringify(toSave(game.state))).toBe(before);
    expect(isFollowing(content, game.state, 'busker')).toBe(true);
    // Straight through where its hotspot stands it.
    game.dispatch({ type: 'walk', to: { x: 9, y: -0.5 } });
    const ys: number[] = [];
    play(8000, () => ys.push(game.state.at.y));
    expect(Math.max(...ys.map((y) => Math.abs(y + 0.5)))).toBeLessThan(1e-6);
  });

  it('must be a character of a room in metres who stands still', () => {
    const wrong = (follow: object, edit: (room: any) => void = () => {}) => () =>
      street((room) => {
        room.follows = [follow];
        edit(room);
      });
    expect(wrong({ by: 'nobody' })).toThrow(/no hotspot of the room/);
    expect(wrong({ by: 'door' })).toThrow(/places no character/);
    expect(wrong({ by: 'busker' }, (room) => (room.hotspots[0].target.pose = 'lean'))).toThrow(/stands still/);
    expect(() => editedRoom('pub', (room) => (room.follows = [{ by: 'busker' }]))).toThrow(/room in metres/);
  });
});
