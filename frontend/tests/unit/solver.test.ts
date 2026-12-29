import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { newGame } from '../../src/domain';
import { edited, files } from './fixtures/content';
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

/** Fixture content where talking to the bartender opens a conversation whose improv node has `improvNode`. */
function withImprovNode(improvNode: Record<string, unknown>) {
  const copy = structuredClone(files);
  copy['content/conversations/intro.json'] = {
    id: 'intro',
    character: 'bartender',
    entry: 'chat',
    nodes: [
      { id: 'chat', type: 'improv', ...improvNode },
      { id: 'bye', type: 'line', speaker: 'bartender', text: 'Not tonight.', next: null },
    ],
  };
  const pub = copy['content/rooms/pub.json'];
  const bartender = pub.hotspots.find((h: { id: string }) => h.id === 'bartender');
  bartender.interactions = [{ verb: 'talk', effects: [{ converse: 'intro' }] }];
  return loadContent(copy);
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

    const result = solve(content, start, { budget: 150, bfsFirst: 30 });
    expect(result.solved).toBe(false);
    if (result.solved) return;
    expect(result.reason).toBe('budget');
    expect(result.expansions).toBeLessThanOrEqual(150);
    expect(explain(result)).toContain('budget');
  });

  it('reports "budget" rather than "stuck" when Phase C is cut off by the budget on a finite puzzle', () => {
    // Five toggle switches; all five must be turned on (greedily seen) and then the first four
    // turned back off (no new atoms until the winning combination unlocks `job`).
    const switches = ['s0', 's1', 's2', 's3', 's4'];
    const content = edited({
      'rooms/street': (room) => {
        for (const id of switches) {
          room.hotspots.push({
            id,
            name: id,
            verb: 'Flip',
            target: { node: 'sign' },
            walkTo: { x: 420, y: 550 },
            interactions: [
              { verb: 'look', when: [{ flag: id }], effects: [{ set: id, to: false }] },
              { verb: 'look', effects: [{ set: id, to: true }] },
            ],
          });
        }
        room.hotspots.push({
          id: 'win',
          name: 'Win',
          verb: 'Check',
          target: { node: 'sign' },
          walkTo: { x: 420, y: 550 },
          interactions: [
            {
              verb: 'look',
              when: [
                { not: { flag: 's0' } },
                { not: { flag: 's1' } },
                { not: { flag: 's2' } },
                { not: { flag: 's3' } },
                { flag: 's4' },
              ],
              effects: [{ reachGoal: 'job' }],
            },
          ],
        });
      },
    });
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const cutOff = solve(content, start, { budget: 120, bfsFirst: 20 });
    expect(cutOff.solved).toBe(false);
    if (cutOff.solved) return;
    expect(cutOff.reason).toBe('budget');

    const full = solve(content, start, { budget: 10_000, bfsFirst: 20 });
    expect(full.solved, explain(full)).toBe(true);
  });

  it('plays an improv node offline fallback that closes the talk before any offers are taken', () => {
    const content = withImprovNode({
      fallback: { line: 'Closing up.', next: 'bye' },
      outcomes: [
        {
          id: 'hired',
          when: 'the cat asks for a job',
          line: 'You start tonight.',
          effects: [{ reachGoal: 'job' }],
          next: null,
        },
      ],
    });
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start);
    expect(result.solved).toBe(false);
    if (result.solved) return;
    expect(result.reason).toBe('stuck');
    expect(result.openGoals).toEqual(['job']);
  });

  it('plays an improv node offline fallback whose effects reach a goal', () => {
    const content = withImprovNode({
      fallback: { line: 'Grab an apron.', effects: [{ reachGoal: 'job' }] },
    });
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start);
    expect(result.solved, explain(result)).toBe(true);
    if (!result.solved) return;
    expect(result.state.act).toBe('two');
  });

  it('keeps an improv node open after a fallback without next so its outcomes can be taken', () => {
    const content = withImprovNode({
      fallback: { line: 'Busy night.', effects: [{ set: 'offered-shift', to: true }] },
      outcomes: [
        {
          id: 'hired',
          when: 'the cat takes the shift',
          line: 'You start tonight.',
          effects: [{ reachGoal: 'job' }],
          next: null,
        },
      ],
    });
    // Gate the `job` goal only via the outcome after fallback sets `offered-shift` (verified via state flag).
    const start = play(content, newGame(content, 1), [{ type: 'begin', opening: true }]).state;

    const result = solve(content, start);
    expect(result.solved, explain(result)).toBe(true);
    if (!result.solved) return;
    expect(result.state.flags['offered-shift']).toBe(true);
  });
});
