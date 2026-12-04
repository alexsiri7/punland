// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply } from '../../src/rules';

// Scenes spec, "Exits", scenario "The Mayor's office, off the High Street": the office's door on
// the High Street, gated as the map's pin is.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

describe("the Mayor's office, off the High Street", () => {
  const onHighStreet = (flags: Record<string, boolean>): GameState => {
    const begun = newGame(content);
    return { ...begun, act: '1', room: 'high-street', at: content.rooms['high-street']!.start, flags: { ...begun.flags, ...flags } };
  };

  it('is a locked blue door until the bartender lets the Mayor slip', () => {
    const { state, events } = play(onHighStreet({}), [activate('office-door')]);
    expect(state.room).toBe('high-street');
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', line: expect.stringMatching(/Locked/) }));
    // The way in isn't there yet.
    expect(play(onHighStreet({}), [activate('mayors-office')]).state.room).toBe('high-street');
  });

  it('takes the cat in once she has, and its door out leads back to it', () => {
    const inside = play(onHighStreet({ 'mayor-lead': true }), [activate('mayors-office')]).state;
    expect(inside.room).toBe('mayors-office');
    const out = play(inside, [activate('door')]).state;
    expect(out.room).toBe('high-street');
    const door = content.rooms['high-street']!.hotspots.find((h) => h.id === 'mayors-office')!;
    expect(out.at).toEqual(door.walkTo);
  });
});
