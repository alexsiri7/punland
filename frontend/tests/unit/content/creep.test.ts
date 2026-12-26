import { describe, expect, it } from 'vitest';
import { CREEP_LOOK_MS, CREEP_WAIT_MS, creeping } from '../../../src/app/creep';
import { playGame } from '../../../src/app/game';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { CREEP_NEAR_M, CREEP_PACE, creepWay, easedMs, type FloorPoint, type GameState, insidePolygon, newGame, NPC_PACE, toSave } from '../../../src/domain';
import { editedRoom } from '../fixtures/content';
import { FakeRenderer, type RendererCall } from '../fakes/renderer';

// Scenes spec: "Creeping up during a chat" (schema 1.108).

const story = loadContent();
const station = story.rooms['coach-station']!;
const HUSK = 'husk-with-me';
const apart = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);
const COP = { x: 2.62, y: -1.29 };
const talking = {
  ...newGame(story),
  act: '3',
  room: 'coach-station',
  at: { x: 3.24, y: -2.25 },
  cue: null,
  hidden: false,
  flags: { 'went-home': true, 'back-in-punland': true, 'keys-briefed': true },
  talking: 'cop',
} as unknown as GameState;

function playing(state: GameState = talking, still = false) {
  const game = new GameSession(story, state, { save: async () => {} });
  const renderer = new FakeRenderer();
  const looks: (string | null)[] = [];
  const creeps = creeping(game, renderer, {
    where: (hotspot) => (hotspot === 'cop' ? COP : null),
    looking: (toward) => looks.push(toward?.get('cop') ?? null),
    still: () => still,
  });
  const play = (ms: number) => {
    for (let t = 0; t < ms; t += 50) creeps.frame(50);
  };
  const rounds = () => renderer.calls.filter((c): c is Extract<RendererCall, { method: 'lookRound' }> => c.method === 'lookRound');
  return { game, renderer, creeps, play, looks, rounds };
}

describe('the way to creep up behind someone', () => {
  it('ends close behind its back, from either side, on the floor', () => {
    for (const player of [talking.at, { x: 1.93, y: -0.53 }, { x: 1.6, y: -1.6 }]) {
      const way = creepWay(COP, player, station.walkable, [])!;
      expect(apart(way.near, COP)).toBeGreaterThan(0.5);
      expect(apart(way.near, COP)).toBeLessThanOrEqual(2 * CREEP_NEAR_M);
      // Behind: further from the player than the one talking is.
      expect(apart(way.near, player)).toBeGreaterThan(apart(COP, player));
      for (const end of way.ends) {
        expect(insidePolygon(end, station.walkable)).toBe(true);
        expect(apart(end, way.near)).toBeGreaterThanOrEqual(0.8);
      }
    }
  });

  it('is none where there is no floor behind it', () => {
    const strip = [{ x: 0, y: -1 }, { x: 2, y: -1 }, { x: 2, y: 0 }, { x: 0, y: 0 }];
    expect(creepWay({ x: 2, y: -0.5 }, { x: 0.8, y: -0.5 }, strip, [])).toBeNull();
  });
});

describe('creeping up during a chat', () => {
  it('Husk waits until the player speaks, then creeps up on the beet cop, who looks round as he strolls away', () => {
    const { creeps, renderer, play, looks, rounds } = playing();
    // Before the player speaks, Husk waits quietly at his spot.
    play(10_000);
    expect(renderer.calls).toEqual([]);
    // First turn: player speaks -> Husk creeps up, cop turns round, Husk strolls away and stops.
    creeps.spoke('cop');
    play(20_000);
    expect(rounds().map((c) => c.toward)).toEqual([HUSK, null]);
    expect(looks.slice(0, 2)).toEqual([HUSK, null]);
    const afterFirst = rounds().length;
    // Standing idle until the player speaks again.
    play(10_000);
    expect(rounds().length).toBe(afterFirst);
    // Second turn: player speaks again -> Husk creeps up from the other side.
    creeps.spoke('cop');
    play(20_000);
    expect(rounds().map((c) => c.toward)).toEqual([HUSK, null, HUSK, null]);
    const steps = renderer.calls.filter((c): c is Extract<RendererCall, { method: 'moveEntity' }> => c.method === 'moveEntity');
    expect(steps.every((s) => s.hotspot === HUSK)).toBe(true);
    for (const [i, call] of renderer.calls.entries()) {
      if (call.method !== 'lookRound' || call.toward !== HUSK) continue;
      const before = renderer.calls.slice(0, i).filter((c) => c.method === 'moveEntity').slice(-10, -1) as typeof steps;
      const after = renderer.calls.slice(i).filter((c) => c.method === 'moveEntity').slice(0, 5) as typeof steps;
      // Slowly up to him, and on at a walk without a stop.
      for (const s of before) expect(apart(s.from, s.to)).toBeLessThanOrEqual(CREEP_PACE * 0.05 + 1e-6);
      for (const s of after) expect(apart(s.from, s.to)).toBeCloseTo(NPC_PACE * 0.05, 2);
    }
  });

  it('walks back to his spot once the chat is over, and the cop is left alone', () => {
    const { game, creeps, renderer, play, rounds } = playing();
    creeps.spoke('cop');
    play(CREEP_WAIT_MS + 4_000);
    expect(creeps.where(HUSK)).not.toBeNull();
    game.dispatch({ type: 'leave' });
    play(8_000);
    expect(creeps.where(HUSK)).toBeNull();
    const last = renderer.calls.filter((c) => c.method === 'moveEntity').at(-1) as { to: FloorPoint };
    expect(apart(last.to, { x: 1.4, y: -1.5 })).toBeLessThan(1e-6);
    const before = rounds().length;
    play(CREEP_LOOK_MS * 4);
    expect(rounds().length).toBe(before);
  });

  it('only while its conditions hold, and never with reduced motion', () => {
    for (const { creeps, renderer, play } of [playing({ ...talking, flags: { ...talking.flags, 'keys-briefed': false } }), playing(talking, true), playing({ ...talking, talking: 'starchy' } as GameState)]) {
      creeps.spoke('cop');
      play(20_000);
      expect(renderer.calls).toEqual([]);
    }
  });

  it('gives him over to a cutscene from where he is', () => {
    const { creeps, play } = playing();
    creeps.spoke('cop');
    play(CREEP_WAIT_MS + 3_000);
    const at = creeps.where(HUSK)!;
    expect(creeps.release('cop')).toBeNull();
    expect(creeps.release(HUSK)).toEqual(at);
    expect(creeps.where(HUSK)).toBeNull();
  });

  it('Only for show: the game and its save stay as they were', () => {
    const { game, creeps, play, rounds } = playing();
    const before = JSON.stringify([game.state, toSave(game.state)]);
    creeps.spoke('cop');
    play(20_000);
    expect(rounds().length).toBeGreaterThan(0);
    expect(JSON.stringify([game.state, toSave(game.state)])).toBe(before);
  });

  it('turns the cop back to the player after each look round', () => {
    const { creeps, renderer, play } = playing();
    creeps.spoke('cop');
    play(20_000);
    creeps.spoke('cop');
    play(20_000);
    const backs = renderer.calls.flatMap((c, i) => (c.method === 'lookRound' && c.toward === null ? [i] : []));
    expect(backs.length).toBeGreaterThan(1);
    for (const i of backs) expect(renderer.calls[i + 1]).toEqual({ method: 'face', hotspot: 'cop', toward: 'player' });
  });

  it('Talking to the one who crept: he stands where he is, and walks on back after', () => {
    const { game, creeps, renderer, play } = playing();
    creeps.spoke('cop');
    play(CREEP_WAIT_MS + 4_000);
    game.dispatch({ type: 'leave' });
    play(300);
    const at = creeps.where(HUSK)!;
    (game as unknown as { current: GameState }).current = { ...game.state, talking: 'husk' } as GameState;
    expect(game.state.talking).toBe('husk');
    renderer.calls.length = 0;
    play(10_000);
    expect(renderer.calls).toEqual([]);
    expect(creeps.where(HUSK)).toEqual(at);
    expect(creeps.held(HUSK)).toBe(true);
    game.dispatch({ type: 'leave' });
    play(10_000);
    expect(creeps.where(HUSK)).toBeNull();
    expect(renderer.calls[0]).toMatchObject({ method: 'play', who: HUSK, clip: 'walk' });
  });

  it('walks, not glides, on home when the drawer of a chat he ended is left', () => {
    const { game, creeps, renderer, play } = playing();
    creeps.spoke('cop');
    play(CREEP_WAIT_MS + 4_000);
    game.dispatch({ type: 'leave' });
    play(300);
    // The conversation's animator has him stand, as Leave does.
    renderer.play(HUSK, 'idle');
    const from = renderer.calls.length;
    play(200);
    const clip = renderer.calls.slice(from).findIndex((c) => c.method === 'play' && c.clip === 'walk');
    const step = renderer.calls.slice(from).findIndex((c) => c.method === 'moveEntity');
    expect(clip).toBeGreaterThanOrEqual(0);
    expect(step).toBeGreaterThan(clip);
  });

  it('sets off for no one while a cutscene has its say', () => {
    const { creeps, renderer, play } = playing({ ...talking, cue: { ms: 60_000, effects: [], hotspot: null } });
    creeps.spoke('cop');
    play(20_000);
    expect(renderer.calls).toEqual([]);
  });

  it.each([
    ['its move', { x: 0.8, y: -1.1 }],
    ['a move to his own spot', { x: 1.4, y: -1.5 }],
  ])('A cutscene takes over: %s sets off from where he is, and he creeps no more', async (_, to) => {
    const room = { ...station, onStart: [{ when: [{ flag: 'cutscene' }], effects: [{ move: HUSK, to }, { say: 'Over there.' }] }] };
    const content = { ...story, rooms: { ...story.rooms, 'coach-station': room } } as typeof story;
    const { talking: _t, ...standing } = talking;
    const game = new GameSession(content, { ...standing, at: { x: 1.93, y: -0.53 }, flags: { ...standing.flags, arrived: true } } as GameState, { save: async () => {} });
    const renderer = new FakeRenderer();
    const container = document.createElement('div');
    document.body.append(container);
    await playGame(container, game, renderer, { turn: async () => ({ line: 'Twenty years on this beat.', options: [], ended: false }) });
    game.dispatch({ type: 'activate', hotspot: 'cop' });
    for (let i = 0; i < 60 && game.state.talking !== 'cop'; i++) renderer.step(50);
    expect(game.state.talking).toBe('cop');
    await new Promise((r) => setTimeout(r, 0));
    const input = container.querySelector<HTMLTextAreaElement>('.dialogue textarea')!;
    const form = container.querySelector<HTMLFormElement>('.dialogue form')!;
    input.value = 'Tell me about yourself';
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    for (let i = 0; i < 80; i++) renderer.step(50);
    const moves = () => renderer.calls.filter((c): c is Extract<RendererCall, { method: 'moveEntity' }> => c.method === 'moveEntity' && c.hotspot === HUSK);
    const at = moves().at(-1)!.to;
    expect(apart(at, { x: 1.4, y: -1.5 })).toBeGreaterThan(0.1);
    const before = moves().length;
    game.dispatch({ type: 'leave' });
    game.dispatch({ type: 'begin', reaction: 0 });
    for (let i = 0; i < 10; i++) renderer.step(50);
    const after = moves().slice(before);
    expect(after).toHaveLength(1);
    expect(after[0]).toMatchObject({ from: at, to });
    // At a walk.
    expect(after[0]!.ms).toBeCloseTo(easedMs(apart(at, to), NPC_PACE), -1);
  });

  it('is wired into the game', async () => {
    const { talking: _t, ...standing } = talking;
    const game = new GameSession(story, { ...standing, at: { x: 1.93, y: -0.53 }, flags: { ...standing.flags, arrived: true } } as GameState, { save: async () => {} });
    const renderer = new FakeRenderer();
    const container = document.createElement('div');
    document.body.append(container);
    await playGame(container, game, renderer, { turn: async () => ({ line: 'Twenty years on this beat.', options: [], ended: false }) });
    game.dispatch({ type: 'activate', hotspot: 'cop' });
    for (let i = 0; i < 60 && game.state.talking !== 'cop'; i++) renderer.step(50);
    expect(game.state.talking).toBe('cop');
    await new Promise((r) => setTimeout(r, 0));
    // Still at his spot before the player speaks.
    for (let i = 0; i < 40; i++) renderer.step(50);
    expect(renderer.calls.some((c) => c.method === 'moveEntity' && c.hotspot === HUSK)).toBe(false);
    // Player speaks -> Husk starts creeping.
    const input = container.querySelector<HTMLTextAreaElement>('.dialogue textarea')!;
    const form = container.querySelector<HTMLFormElement>('.dialogue form')!;
    input.value = 'Tell me about yourself';
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    for (let i = 0; i < 200; i++) renderer.step(50);
    expect(renderer.calls.some((c) => c.method === 'moveEntity' && c.hotspot === HUSK)).toBe(true);
  });

  it('must be of two characters of the room, the one who creeps standing still', () => {
    const wrong = (creep: object) => () =>
      editedRoom('street', (room) => {
        room.creeps = [creep];
      });
    expect(wrong({ by: 'nowhere', upOn: 'sign' })).toThrow(/no hotspot of the room/);
    expect(wrong({ by: 'sign', upOn: 'sign' })).toThrow(/places no character/);
    const pub = (pose?: string) => () =>
      editedRoom('pub', (room) => {
        room.creeps = [{ by: 'busker', upOn: 'bartender' }];
        if (pose) room.hotspots.find((h: { id: string }) => h.id === 'busker').target.pose = pose;
      });
    expect(pub()).not.toThrow();
    for (const pose of ['sit', 'lean']) expect(pub(pose)).toThrow(/stands still/);
  });
});
