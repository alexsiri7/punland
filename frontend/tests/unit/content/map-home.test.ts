// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import { apply } from '../../../src/rules';

// The map is Punland's: used at home in Literal Village (Act 3 before leaving home, and Act 4's
// homecoming), even from the phone's online world, it says so and never opens the town map.

const content = loadContent();
const useMap: Command = { type: 'useItem', item: 'map' };

function use(state: GameState): { state: GameState; events: GameEvent[] } {
  let step = apply(content, state, useMap);
  const events = [...step.events];
  while (step.state.walk || step.state.cue) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

function atHome(act: string, room: string): GameState {
  const game = newGame(content);
  return {
    ...game,
    act,
    room,
    at: { ...content.rooms[room]!.start },
    flags: { ...game.flags, 'crows-marked': true },
    inventory: { carried: ['map'], pickedUp: ['map'] },
  };
}

describe('the map at home in Literal Village', () => {
  it.each([
    ['Act 3, before leaving home', atHome('3', 'literal-village')],
    ['Act 3, on the phone', atHome('3', 'feed')],
    ["Act 4's homecoming", atHome('4-home', 'literal-village-later')],
  ])('%s: the map says so and does not open', (_, state) => {
    const { state: after, events } = use(state);
    expect(after.room).toBe(state.room);
    expect(events.some((e) => e.type === 'said')).toBe(true);
  });

  it('opens once he has left home in Act 3', () => {
    const state = { ...atHome('3', 'coach-station'), goals: ['find-out', 'meet-detectives', 'leave-home'] };
    expect(use(state).state.room).toBe('map');
  });
});
