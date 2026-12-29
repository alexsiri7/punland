// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { startState } from '../../../src/app/draft';
import { loadContent } from '../../../src/content';
import type { Command, Condition, GameState, ItemId } from '../../../src/domain';
import { allHold, apply, meeting } from '../../../src/rules';

// Scenes spec, "The map is the way to navigate": outdoor places connect through the map rather
// than straight to one another, every street room is reachable, and the map opens anywhere in the
// street once The Three Crows is marked on it.

const content = loadContent();
const useMap: Command = { type: 'useItem', item: 'map' };

function play(state: GameState, commands: readonly Command[]): GameState {
  for (const command of commands) {
    let step = apply(content, state, command);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    }
    state = step.state;
  }
  return state;
}

/** Where a room's interactions, cutscenes and the map pins lead, whatever their conditions. */
function exits(room: string): string[] {
  const r = content.rooms[room]!;
  const effects = [
    ...r.hotspots.flatMap((h) => h.interactions.flatMap((i) => i.effects)),
    ...(r.onStart ?? []).flatMap((o) => o.effects),
  ];
  return effects.flatMap((e) => ('goTo' in e ? [e.goTo] : []));
}

/** The rooms an act sends the player to: its start, and every goTo in its effects (Act 4's endings). */
function actRooms(): string[] {
  const rooms = new Set<string>();
  const walk = (value: unknown): void => {
    if (Array.isArray(value)) value.forEach(walk);
    else if (value !== null && typeof value === 'object') {
      const entry = value as Record<string, unknown>;
      if (typeof entry.goTo === 'string') rooms.add(entry.goTo);
      Object.values(entry).forEach(walk);
    }
  };
  for (const act of Object.values(content.acts)) {
    if (act.start?.room) rooms.add(act.start.room);
    walk(act);
  }
  return [...rooms];
}

/** The places outdoors, each a pin on the map. */
const OUTDOORS = ['coach-station', 'opening', 'high-street'];

describe('getting around by the map', () => {
  it('has no markers: no outdoor place leads straight to another, only to the map or indoors', () => {
    for (const room of OUTDOORS) {
      for (const to of exits(room)) expect(OUTDOORS, `${room} -> ${to}`).not.toContain(to);
    }
    const pins = exits('map');
    for (const room of [...OUTDOORS, 'city-hall']) expect(pins).toContain(room);
  });

  it('reaches every room of the street from the coach station or where an act takes the player, the map opening anywhere in the street', () => {
    const street = Object.keys(content.rooms).filter((id) => content.rooms[id]!.world === 'street');
    const seen = new Set(['coach-station', ...actRooms().filter((id) => content.rooms[id]?.world === 'street')]);
    const queue = [...seen];
    while (queue.length > 0) {
      const room = queue.shift()!;
      for (const to of [...exits(room), 'map']) {
        if (!seen.has(to) && content.rooms[to]?.world === 'street') {
          seen.add(to);
          queue.push(to);
        }
      }
    }
    expect([...seen].sort()).toEqual(street.sort());
  });

  it('can always open the map in the street once the pub is marked on it, outside the pub and Holding Pen gates', () => {
    const at = startState(content, { act: '1' });
    if ('problem' in at) throw new Error(at.problem);
    const when: Condition[] = [{ has: 'map' as ItemId }, { flag: 'crows-marked' }];
    const withMap = meeting(content, at.state, when);
    expect(when.filter((c) => !allHold(content, withMap, [c]))).toEqual([]);
    for (const room of ['coach-station', 'opening', 'high-street', 'music-shop', 'mayors-office', 'pub']) {
      const there = { ...withMap, room, at: { ...content.rooms[room]!.start } };
      expect(play(there, [useMap]).room, room).toBe('map');
    }
  });
});
