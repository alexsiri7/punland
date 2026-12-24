// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { presetState, presetsOf } from '../../src/app/presets';
import { loadContent } from '../../src/content';
import type { GameState } from '../../src/domain';
import { apply, type Command } from '../../src/rules';

// Each ending plays in a place of its own that no pin on the map leads back to: a blind player opened
// the map on the Bowl's stage and could never return to play (2026-12-24). The map stays behind at
// closing time, and changing worlds comes back to where the ending plays.
const content = loadContent();

function play(state: GameState, ...commands: Command[]): GameState {
  const run = (command: Command) => {
    state = apply(content, state, command).state;
  };
  for (const command of commands) {
    run(command);
    for (let i = 0; i < 2000 && (state.walk !== null || state.cue !== null || state.saying !== null); i++) run({ type: 'tick', dtMs: 200 });
  }
  return state;
}

/** The ending `preset` leads to, just begun, by way of closing time with the map in the bag. */
function ending(preset: string): GameState {
  const result = presetState(content, presetsOf(content).find((p) => p.id === preset)!);
  if ('problem' in result) throw new Error(result.problem);
  const { state } = result;
  const carried = [...new Set([...state.inventory.carried, 'map', 'empty-glass'])];
  const night = play({ ...state, inventory: { ...state.inventory, carried } }, { type: 'begin', ...result.begin });
  return play(night, { type: 'trigger', character: 'bartender', trigger: 'said-goodnight' }, { type: 'leave' });
}

describe('The endings of Act 4', () => {
  it.each(['studio', 'star', 'online', 'songwriter', 'band'])('keeps the player where the %s ending plays', (id) => {
    const start = ending(`act4-${id}`);
    expect(start.act).toBe(`4-${id}`);
    expect(start.inventory.carried).not.toContain('map');
    const room = start.room;
    expect(play(start, { type: 'useItem', item: 'map' }).room).toBe(room);

    const world = content.rooms[room]!.world;
    for (const other of content.worlds.filter((w) => w.id !== world)) {
      const back = play(start, { type: 'enterWorld', world: other.id }, { type: 'enterWorld', world });
      expect(back.room, `back from ${other.id}`).toBe(room);
    }
  });
});
