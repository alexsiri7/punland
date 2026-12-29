// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { startState } from '../../../src/app/draft';
import { loadContent } from '../../../src/content';
import type { GameState } from '../../../src/domain';
import { explain, play, solve } from '../solver';

// Progress spec, "Every act can be finished without the AI": every act in the live story is
// finishable from its own start using only what the game offers without the AI.

const content = loadContent();

function beginAct(act: string, tweak?: (state: GameState) => GameState): GameState {
  const started = startState(content, { act });
  if ('problem' in started) throw new Error(started.problem);
  const initial: GameState = { ...started.state, weekSeed: 1 };
  const ready = tweak ? tweak(initial) : initial;
  return play(content, ready, [{ type: 'begin', opening: true }]).state;
}

describe('every act finishes without the AI', () => {
  it.each(content.acts)(
    'finishes act "$id" ($name) from its start',
    (act) => {
      const start = beginAct(act.id);
      const result = solve(content, start);
      expect(result.solved, explain(result)).toBe(true);
    },
    180_000,
  );

  it(
    'finishes Act 1 when the broken guitar is already left at the music shop',
    () => {
      const start = beginAct('1', (state) => ({
        ...state,
        inventory: {
          carried: [...state.inventory.carried.filter((item) => item !== 'broken-guitar'), 'repair-ticket'],
          pickedUp: [...state.inventory.pickedUp, 'repair-ticket'],
        },
        flags: { ...state.flags, 'guitar-at-shop': true },
      }));
      const result = solve(content, start);
      expect(result.solved, explain(result)).toBe(true);
    },
    180_000,
  );
});
