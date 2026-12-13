// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import {
  type Content,
  fromSave,
  type GameEvent,
  type GameState,
  gameFacts,
  hotspotName,
  nameOf,
  newGame,
  saysName,
  toSave,
} from '../../src/domain';
import { apply, type Command } from '../../src/rules';
import { files } from './fixtures/content';

// Scenes spec, "Strangers until they say their name" (schema 1.65): a character with a `stranger`
// description is called by it until its name is said in a line the player hears.

function given(edit: (copy: Record<string, any>) => void = () => {}): Content {
  const copy = structuredClone(files);
  const busker = copy['content/characters.json'].characters.find((c: { id: string }) => c.id === 'busker');
  Object.assign(busker, { name: 'Bob Marrow', stranger: 'Busker in a scarf' });
  const hotspot = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
  hotspot.name = 'Bob Marrow';
  edit(copy);
  return loadContent(copy);
}

function play(c: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(c, state, command);
  events.push(...step.events);
  while (step.state.walk || step.state.cue) {
    step = apply(c, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

const inPub = (c: Content): GameState => ({ ...newGame(c), room: 'pub', visited: ['pub'] });
const busker = (c: Content) => c.rooms.pub!.hotspots.find((h) => h.id === 'busker')!;

describe('saysName', () => {
  it('finds the whole name in any case, hyphens or not, and the first name as written', () => {
    expect(saysName('Bob Marrow', "Name's Bob Marrow.")).toBe(true);
    expect(saysName('Bob Marrow', 'bob marrow, that is')).toBe(true);
    expect(saysName('Bob Marrow', 'Call me Bob.')).toBe(true);
    expect(saysName('Kurt Cobb-ain', 'Kurt Cobbain, sulking.')).toBe(true);
    expect(saysName('Kurt Cobb-ain', 'I am Kurt.')).toBe(true);
  });

  it("doesn't take a word inside another, a lower-case first name, or a title", () => {
    expect(saysName('Husk', 'A husky voice.')).toBe(false);
    expect(saysName('Egg Sheeran', 'An egg for the omelette.')).toBe(false);
    expect(saysName('Mr P. Ano', 'Mr Smith is out.')).toBe(false);
    expect(saysName('Mr P. Ano', 'Ask Mr P. Ano.')).toBe(true);
    expect(saysName('Bob Marrow', 'Bobby is here.')).toBe(false);
  });
});

describe('a stranger', () => {
  // Scenario: Talking to someone for the first time
  it('is called by its description until its name is heard', () => {
    const c = given();
    const state = inPub(c);
    expect(nameOf(c, state, 'busker')).toBe('Busker in a scarf');
    expect(hotspotName(c, state, busker(c))).toBe('Busker in a scarf');
    expect(gameFacts(c, state).strangers).toEqual(['busker']);
  });

  it('is known by name from the start without a description', () => {
    const c = given();
    expect(nameOf(c, inPub(c), 'bartender')).toBe('Bartender');
  });

  // Scenario: Hearing the name
  it('is called by its name once a line the player hears says it, and still after a save', () => {
    const c = given((copy) => {
      const hotspot = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
      hotspot.interactions[0].effects[0] = { say: "Evening. Name's Bob.", by: 'busker' };
    });
    const { state, events } = play(c, inPub(c), { type: 'activate', hotspot: 'busker' });
    expect(events).toContainEqual({ type: 'named', character: 'busker' });
    expect(nameOf(c, state, 'busker')).toBe('Bob Marrow');
    expect(hotspotName(c, state, busker(c))).toBe('Bob Marrow');
    expect(gameFacts(c, state).strangers).toBeUndefined();
    expect(nameOf(c, fromSave(toSave(state, c), c), 'busker')).toBe('Bob Marrow');
  });

  it('a hotspot called by the description goes by the name once it is heard', () => {
    // The bartender's hotspots say "Bartender"; once the player hears "Nina", they say Nina.
    const c = given((copy) => {
      const hotspot = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
      hotspot.name = 'Busker in a scarf';
    });
    expect(hotspotName(c, inPub(c), busker(c))).toBe('Busker in a scarf');
    expect(hotspotName(c, { ...inPub(c), named: ['busker'] }, busker(c))).toBe('Bob Marrow');
  });

  it('is named by a line heard in a conversation (an improv line)', () => {
    const c = given();
    const { state, events } = play(c, inPub(c), { type: 'heard', line: 'That busker? Bob Marrow, the old softie.' });
    expect(events.filter((e) => e.type === 'named')).toEqual([{ type: 'named', character: 'busker' }]);
    expect(state.named).toEqual(['busker']);
  });

  it('stays a stranger while lines say other things, and after a save', () => {
    const c = given();
    const { state, events } = play(c, inPub(c), { type: 'activate', hotspot: 'busker' });
    expect(events.some((e) => e.type === 'named')).toBe(false);
    expect(nameOf(c, fromSave(toSave(state, c), c), 'busker')).toBe('Busker in a scarf');
  });

  it("knows everyone talked to in a save from before names were heard", () => {
    const c = given();
    const { named: _, ...old } = toSave({ ...inPub(c), met: { busker: { how: 'talked', room: 'pub' } } }, c);
    expect(nameOf(c, fromSave(old, c), 'busker')).toBe('Bob Marrow');
  });
});

// Scenes spec, "A thing goes by what the player knows it as" (schema 1.67): a hotspot's `names`
// call it something else while their conditions hold, the first that holds.
describe("a hotspot's names", () => {
  const withNames = (names: unknown) =>
    given((copy) => {
      const hotspot = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
      hotspot.names = names;
    });

  it('is its name until a name of its holds, then the first that holds', () => {
    const c = withNames([
      { when: [{ flag: 'tip-taken' }], name: 'Bob Marrow, tip taken' },
      { when: [{ visited: 'pub' }], name: 'Bob Marrow by the door' },
    ]);
    const state = { ...inPub(c), named: ['busker'] };
    expect(hotspotName(c, { ...state, visited: [] }, busker(c))).toBe('Bob Marrow');
    expect(hotspotName(c, state, busker(c))).toBe('Bob Marrow by the door');
    expect(hotspotName(c, { ...state, flags: { ...state.flags, 'tip-taken': true } }, busker(c))).toBe(
      'Bob Marrow, tip taken',
    );
  });

  it('still calls a stranger by its description inside the name', () => {
    const c = withNames([{ when: [{ visited: 'pub' }], name: 'Bob Marrow by the door' }]);
    expect(hotspotName(c, inPub(c), busker(c))).toBe('Busker in a scarf by the door');
  });

  it('refuses a name without conditions or text', () => {
    expect(() => withNames([{ name: 'Busker' }])).toThrow(/when/);
    expect(() => withNames([{ when: [] }])).toThrow(/name/);
  });
});
