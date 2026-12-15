// @vitest-environment node
import { describe, expect, it } from 'vitest';
import {
  type CharacterId,
  fromSave,
  type GameState,
  type ItemId,
  gameFacts,
  isSaveGame,
  newGame,
  toSave,
} from '../../src/domain';
import { allHold, apply, type Command, type GameEvent, meeting } from '../../src/rules';
import { content, edited } from './fixtures/content';

// Inventory spec, "Wearing an item" (#483, schema 1.36): a `wear` effect puts on a carried item, a
// `takeOff` or the item leaving the inventory takes it off, `wearing` holds meanwhile, and saves
// and the turn's facts keep it.

/** An item id, as content validation brands it. */
const item = (id: string) => id as ItemId;

const tick = (dtMs = 100): Command => ({ type: 'tick', dtMs });
type Step = { state: GameState; events: GameEvent[] };

/** Applies the command, then ticks until the player stands still and no cutscene waits. */
function run(given: typeof content, state: GameState, command: Command): Step {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, tick());
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}

/** The fixture with the bar running `effects` when looked at. */
const barDoes = (effects: unknown[]) =>
  edited({
    'rooms/pub': (room) =>
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({ verb: 'look', effects }),
  });

const inPub = (given = content, state: Partial<GameState> = {}): GameState => ({
  ...newGame(given),
  room: 'pub',
  at: { x: 800, y: 550 },
  ...state,
});

const look = (given: typeof content, state: GameState) => run(given, state, { type: 'activate', hotspot: 'bar' });
const wornEvents = (events: GameEvent[]) => events.filter((e) => e.type === 'wore' || e.type === 'tookOff' || e.type === 'itemRemoved');

describe('wearing an item', () => {
  it('puts on a carried item: `wearing` holds, and it says so', () => {
    const given = barDoes([{ wear: 'guitar' }]);
    const { state, events } = look(given, inPub(given));
    expect(state.worn).toEqual(['guitar']);
    expect(wornEvents(events)).toEqual([{ type: 'wore', item: 'guitar', worn: ['guitar'] }]);
    expect(allHold(given, state, [{ wearing: item('guitar') }])).toBe(true);
    expect(allHold(given, state, [{ not: { wearing: item('flyer') } }])).toBe(true);
  });

  it('puts on nothing not carried, and nothing twice', () => {
    const given = barDoes([{ wear: 'flyer' }, { wear: 'guitar' }, { wear: 'guitar' }]);
    const { state, events } = look(given, inPub(given));
    expect(state.worn).toEqual(['guitar']);
    expect(wornEvents(events)).toEqual([{ type: 'wore', item: 'guitar', worn: ['guitar'] }]);
  });

  it('takes it off with `takeOff`, and with nothing left on, wears nothing', () => {
    const given = barDoes([{ takeOff: 'guitar' }, { takeOff: 'flyer' }]);
    const { state, events } = look(given, inPub(given, { worn: ['guitar'] }));
    expect(state.worn).toBeUndefined();
    expect(wornEvents(events)).toEqual([{ type: 'tookOff', item: 'guitar', worn: [] }]);
    expect(allHold(given, state, [{ wearing: item('guitar') }])).toBe(false);
  });

  it('takes it off when the item is dropped or given away, before it leaves the inventory', () => {
    const given = barDoes([{ take: 'guitar' }]);
    const { state, events } = look(given, inPub(given, { worn: ['guitar'] }));
    expect(state.inventory.carried).not.toContain('guitar');
    expect(state.worn).toBeUndefined();
    expect(wornEvents(events)).toEqual([
      { type: 'tookOff', item: 'guitar', worn: [] },
      { type: 'itemRemoved', item: 'guitar' },
    ]);
  });

  it('takes it off when dev mode puts the item away', () => {
    const { state, events } = apply(content, inPub(content, { worn: ['guitar'] }), { type: 'devItem', item: 'guitar', carried: false });
    expect(state.worn).toBeUndefined();
    expect(wornEvents(events)).toEqual([
      { type: 'tookOff', item: 'guitar', worn: [] },
      { type: 'itemRemoved', item: 'guitar' },
    ]);
  });

  it('is met as a cutscene asks: worn, so carried too; or not worn', () => {
    const met = meeting(content, newGame(content), [{ wearing: item('flyer') }]);
    expect(met.inventory.carried).toContain('flyer');
    expect(met.worn).toEqual(['flyer']);
    const off = meeting(content, { ...newGame(content), worn: ['guitar'] }, [{ not: { wearing: item('guitar') } }]);
    expect(off.worn).toBeUndefined();
    expect(off.inventory.carried).toContain('guitar');
    const gone = meeting(content, { ...newGame(content), worn: ['guitar'] }, [{ not: { has: item('guitar') } }]);
    expect(gone.worn).toBeUndefined();
  });

  it('marks talked characters as parted so dev presets report them in facts.met', () => {
    const bartender = 'bartender' as CharacterId;
    const talked = meeting(content, newGame(content), [{ talked: bartender }]);
    expect(talked.met[bartender]?.parted).toBe(true);
    expect(gameFacts(content, talked).met).toContain(bartender);
  });
});

describe('a save of what is worn', () => {
  it('keeps what is worn', () => {
    const state: GameState = { ...newGame(content), worn: ['guitar'] };
    const save = toSave(state, content);
    expect(save.worn).toEqual(['guitar']);
    expect(isSaveGame({ ...save, savedAt: 'now' })).toBe(true);
    expect(fromSave(save, content).worn).toEqual(['guitar']);
  });

  it('leaves it out when nothing is worn, and an older save resumes wearing nothing', () => {
    const save = toSave(newGame(content), content);
    expect(save).not.toHaveProperty('worn');
    expect(fromSave(save, content)).not.toHaveProperty('worn');
  });

  it('resumes wearing only what is still carried and the game still has', () => {
    const save = { ...toSave(newGame(content), content), worn: ['guitar', 'flyer', 'kazoo'] };
    expect(fromSave(save, content).worn).toEqual(['guitar']);
    expect(isSaveGame({ ...save, savedAt: 'now', worn: 'guitar' })).toBe(false);
  });
});

describe("a turn's facts", () => {
  it('list what the player wears, by id and by name', () => {
    const facts = gameFacts(content, { ...newGame(content), worn: ['guitar'] });
    expect(facts.wearing).toEqual(['guitar']);
    expect(facts.story.wearing).toEqual(['Guitar']);
    expect(gameFacts(content, newGame(content)).wearing).toEqual([]);
  });
});
