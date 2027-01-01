// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { type Command, type FloorPoint, type GameEvent, type GameState, footprint, insideObstacle, newGame, type RoomId, walkSpace } from '../../../src/domain';
import { apply } from '../../../src/rules';
import { having } from '../../support/story';
import { FakeRenderer } from '../fakes/renderer';

// Scenes spec, "Characters walk their rounds" and "Walking round characters and props": a character
// a cutscene's move takes off its rounds stands where it was left, walked round by everyone, until
// the player comes into the room again. Here the Co-op's hen, whom the fox scares into laying an egg.

const content = loadContent();
const coop = content.rooms['co-op']!;
const targetOf = (id: string) => coop.hotspots.find((h) => h.id === id)!.target as { at: FloorPoint };

const seeded = (seed: number) => () => {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 2 ** 32;
};

/** Act 1 in the Co-op, the fox right behind. */
const foxFollows = (): GameState => ({
  ...newGame(content),
  act: '1',
  room: 'co-op' as RoomId,
  at: { ...coop.start },
  flags: { 'chef-briefed': true, 'sign-graffitied': true, 'fox-following': true },
});

/** Runs a command and all it sets off, without a renderer. */
function settle(state: GameState, command: Command, events: GameEvent[] = []): GameState {
  let step = apply(content, state, command);
  events.push(...step.events);
  for (let i = 0; (step.state.walk || step.state.cue) && i < 4000; i++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return step.state;
}

describe('a character a move takes off its rounds', () => {
  it('stops, her back to the door, before the fox comes in', () => {
    const events: GameEvent[] = [];
    settle(foxFollows(), { type: 'begin' }, events);
    const stopped = events.findIndex((e) => e.type === 'entityMoved' && e.hotspot === 'eggy-pop');
    const enters = events.findIndex((e) => e.type === 'wentThrough' && e.who === 'fox-in-coop' && e.way === 'in');
    expect(stopped).toBeGreaterThan(-1);
    expect(enters).toBeGreaterThan(stopped);
    const hen = targetOf('eggy-pop').at;
    const { to } = events[stopped] as { to: FloorPoint };
    expect(Math.hypot(to.x - hen.x, to.y - hen.y)).toBeLessThan(1);
    // Dev-site report cmyd8awf0: she looks away from where he comes to stand until he has spoken, and then at him.
    const fox = (having(coop.onStart, { set: 'egg-laid' }).effects.find((e) => 'enter' in e) as { to: FloorPoint }).to;
    const faced = events.flatMap((e, i) => (e.type === 'faced' && e.who === 'eggy-pop' ? [{ i, toward: e.toward as FloorPoint }] : []));
    const spoke = events.findIndex((e) => e.type === 'said' && e.by === 'pub-regular-fox');
    expect(faced[0]!.i).toBeLessThan(enters);
    expect((faced[0]!.toward.x - to.x) * (fox.x - to.x)).toBeLessThan(0);
    expect(faced[1]!.i).toBeGreaterThan(spoke);
    expect(faced[1]!.toward).toEqual(fox);
  });

  it.each([1, 2, 3])('is steered round by the others, during the scene and after it (seed %i)', (seed) => {
    const session = new GameSession(content, foxFollows(), { save: async () => {} });
    const rounds = patrols(session, new FakeRenderer(), seeded(seed));
    session.locate = (h) => rounds.where(h);
    session.dispatch({ type: 'begin' });
    rounds.shown();
    const others = coop.hotspots.filter((h) => 'entity' in h.target && h.target.patrol && h.id !== 'eggy-pop').map((h) => h.id);
    const space = walkSpace(coop.units);
    const through: string[] = [];
    let passed = 0;
    for (let t = 0; t < 120_000; t += 50) {
      session.dispatch({ type: 'tick', dtMs: 50 });
      rounds.frame(50);
      const hen = session.state.placed['co-op/eggy-pop']!;
      const stands = footprint(space.to(hen));
      for (const id of others) {
        const at = rounds.where(id);
        if (!at) continue;
        if (Math.hypot(at.x - hen.x, at.y - hen.y) < 1) passed++;
        if (insideObstacle(space.to(at), stands)) through.push(`${id} at ${t} ms`);
      }
    }
    expect(passed).toBeGreaterThan(0);
    expect(through).toEqual([]);
  });

  it('is walked round by the player', () => {
    const laid = settle(foxFollows(), { type: 'begin' });
    const hen = laid.placed['co-op/eggy-pop']!;
    let state: GameState = { ...laid, at: { x: hen.x - 1.5, y: hen.y } };
    state = apply(content, state, { type: 'walk', to: { x: hen.x + 1.5, y: hen.y } }).state;
    let nearest = Infinity;
    for (let i = 0; state.walk && i < 400; i++) {
      state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
      nearest = Math.min(nearest, Math.hypot(state.at.x - hen.x, state.at.y - hen.y));
    }
    expect(state.at.x).toBeGreaterThan(hen.x + 1);
    expect(nearest).toBeGreaterThan(0.3);
  });

  it('is back on her rounds when the player returns, while one without rounds stays where it was left', () => {
    const laid = settle(foxFollows(), { type: 'begin' });
    const left = { x: 5.9, y: -1.3 };
    const outside = settle({ ...laid, placed: { ...laid.placed, 'co-op/landlord': left } }, { type: 'activate', hotspot: 'door' });
    expect(outside.room).toBe('high-street');
    expect(outside.placed['co-op/eggy-pop']).toBeDefined();
    const back = settle(outside, { type: 'activate', hotspot: 'co-op-door' });
    expect(back.room).toBe('co-op');
    expect(back.placed['co-op/eggy-pop']).toBeUndefined();
    expect(back.placed['co-op/landlord']).toEqual(left);
  });
});
