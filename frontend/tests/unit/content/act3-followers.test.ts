// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameState, newGame, pageLikes, statValue } from '../../../src/domain';
import { apply } from '../../../src/rules';

const content = loadContent();

function play(state: GameState, commands: readonly Command[]): GameState {
  for (const command of commands) {
    let step = apply(content, state, command);
    let guard = 0;
    while ((step.state.walk || step.state.cue) && guard < 4000) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      guard++;
    }
    state = step.state;
  }
  return state;
}

// Alex 2026-12-16: in Act 3 the cat is wanted, his band poached and his page dead: 0 followers and 0 likes.
// Act 4 (the encore) gives back the followers he had, as he is famous again.
describe('followers and likes across Act 3', () => {
  const base = newGame(content);
  const act2: GameState = {
    ...base,
    act: '2',
    room: 'pub',
    at: { ...content.rooms['pub']!.start },
    stats: { ...base.stats, followers: 640, posts: 3 },
  };

  it('Act 3 begins with 0 followers and 0 likes on the page', () => {
    expect(pageLikes(statValue(content, act2, 'followers'), 3)).toBeGreaterThan(0);
    const act3 = play(act2, [{ type: 'devGoal', goal: 'star-act2', reached: true }]);
    expect(act3.act).toBe('3');
    expect(statValue(content, act3, 'followers')).toBe(0);
    expect(pageLikes(statValue(content, act3, 'followers'), statValue(content, act3, 'posts'))).toBe(0);
  });

  it('Act 4 gives the followers back', () => {
    const act3 = play(act2, [{ type: 'devGoal', goal: 'star-act2', reached: true }]);
    const act4 = play(act3, [
      { type: 'devGoal', goal: 'find-out', reached: true },
      { type: 'devGoal', goal: 'clear-name', reached: true },
      { type: 'devGoal', goal: 'play-prime-slot', reached: true },
    ]);
    expect(act4.act).toBe('4');
    expect(statValue(content, act4, 'followers')).toBe(640);
  });
});
