// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';
import { hotspotIn, linesOf } from './files';

// Scenes spec, "Exits", scenario "The Mayor's office, by the map": no door on the High Street,
// City Hall's pin on the map once Bob Marrow has marked it, her office through its grand door, and
// City Hall's own door out opens the map.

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

/** The rooms a hotspot's interactions go to. */
const goesTo = (room: string) =>
  content.rooms[room]!.hotspots.flatMap((h) => h.interactions.flatMap((i) => i.effects.flatMap((e) => ('goTo' in e ? [e.goTo] : []))));

describe("the Mayor's office, by the map", () => {
  const onMap = (flags: Record<string, boolean>): GameState => {
    const begun = newGame(content);
    return { ...begun, act: '1', room: 'map', at: content.rooms.map!.start, inventory: { ...begun.inventory, carried: [...begun.inventory.carried, 'map'] }, flags: { ...begun.flags, ...flags } };
  };
  const pin = content.rooms.map!.hotspots.find((h) => h.id === 'mayors-office')!;

  it('has no door on the High Street, or on any outdoor place', () => {
    for (const room of ['coach-station', 'opening', 'high-street']) expect(goesTo(room)).not.toContain('mayors-office');
  });

  it('is through City Hall, on the map only once it is marked', () => {
    expect(isPresent(content, onMap({}), pin)).toBe(false);
    const marked = onMap({ 'mayor-lead': true });
    expect(isPresent(content, marked, pin)).toBe(true);
    const hall = play(marked, [activate('mayors-office')]).state;
    expect(hall.room).toBe('city-hall');
    expect(play(hall, [activate('mayors-door')]).state.room).toBe('mayors-office');
  });

  it('leads back to City Hall, whose door out opens the map, and closing the map goes back in', () => {
    const office = play(onMap({ 'mayor-lead': true }), [activate('mayors-office'), activate('mayors-door')]).state;
    const inside = play(office, [activate('door')]).state;
    expect(inside.room).toBe('city-hall');
    const { state: out, events } = play(inside, [activate('door')]);
    expect(out.room).toBe('map');
    expect(events).toContainEqual({ type: 'said', line: linesOf(hotspotIn(content, 'city-hall', 'door'))[0], by: 'player' });
    expect(play(out, [{ type: 'useItem', item: 'map' }]).state.room).toBe('city-hall');
  });
});
