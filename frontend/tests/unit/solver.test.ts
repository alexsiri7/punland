import { describe, expect, it } from 'vitest';
import { newGame } from '../../src/domain';
import { edited } from './fixtures/content';
import { explain, play, solve } from './solver';

/** Fixture content with a bartender trigger that reaches `job`, either AI-only or with an offline `ask`. */
function withJobTrigger(offlineAsk?: string) {
  return edited({
    characters: (file) => {
      const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
      bartender.triggers = [
        {
          id: 'hired',
          condition: 'the player asks for a job',
          line: 'You start tonight.',
          ...(offlineAsk !== undefined && { ask: offlineAsk }),
          onFire: [{ effects: [{ reachGoal: 'job' }] }],
        },
      ];
    },
  });
}

describe('no-AI act solver (fixtures)', () => {
  it('fails with the open goal named when a goal can only be reached by the AI', () => {
    const content = withJobTrigger();
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start);
    expect(result.solved).toBe(false);
    if (result.solved) return;
    expect(result.reason).toBe('stuck');
    expect(result.openGoals).toEqual(['job']);
    expect(explain(result)).toContain('job');
  });

  it('solves when the trigger has an offline ask, and the returned path replays to finish the act', () => {
    const content = withJobTrigger('Any work going?');
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start);
    expect(result.solved, explain(result)).toBe(true);
    if (!result.solved) return;
    expect(result.state.act).toBe('two');

    let state = start;
    let ended = false;
    for (const move of result.path) {
      const step = play(content, state, move);
      state = step.state;
      ended = step.ended;
    }
    expect(ended).toBe(true);
    expect(state.act).toBe('two');
  });

  it('stops with reason "budget" on an endlessly repeatable stat action', () => {
    const content = edited({
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions[0].effects.push({ changeStat: 'fame', by: 1 });
      },
    });
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start, { budget: 150, bfsFirst: 30, bfsStall: 50 });
    expect(result.solved).toBe(false);
    if (result.solved) return;
    expect(result.reason).toBe('budget');
    expect(result.expansions).toBeLessThanOrEqual(150);
    expect(explain(result)).toContain('budget');
  });
});
