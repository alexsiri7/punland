import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type GameState, newGame, statValue, toSave } from '../../src/domain';
import { startState } from '../../src/app/draft';
import { apply, meeting } from '../../src/rules';
import { edited, files } from './fixtures/content';

// Progress spec: "Stats that add what is carried" (schema 1.93): a stat's `plusCarried` adds, for
// each item the player carries now, that item's number, e.g. his weight on a scale.

const STATS = [
  { id: 'fame', name: 'Fame', start: 0 },
  { id: 'weight', name: 'Weight', start: 7, hidden: true, plusCarried: { guitar: 3, string: 1 } },
  { id: 'sack', name: 'Sack', start: 8, hidden: true },
  { id: 'sack-with-cat', name: 'Sack with the cat', sumOf: ['sack', 'weight'], hidden: true },
];

const game = (effects: unknown[]) =>
  edited({
    stats: (file) => (file.stats = STATS),
    'rooms/street': (room) => {
      const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
      sign.interactions = [{ verb: 'look', effects }];
    },
  });

function look(content: ReturnType<typeof game>, state: GameState) {
  const events = [];
  let step = apply(content, { ...state, room: 'street', at: { x: 420, y: 550 } }, { type: 'activate', hotspot: 'sign' });
  events.push(...step.events);
  while (step.state.walk || step.state.cue) {
    step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

const said = (events: { type: string }[]) => events.flatMap((e) => (e.type === 'said' ? [(e as unknown as { line: string }).line] : []));

describe('a stat that adds what the player carries', () => {
  it('reads as its own value plus each carried item, in lines, sums and conditions, and saves only its own', () => {
    const content = game([{ say: 'The needle says {stat:weight} kilos.' }]);
    const start = newGame(content);
    expect(start.inventory.carried).toEqual(['guitar']);
    expect(statValue(content, start, 'weight')).toBe(10);
    expect(statValue(content, start, 'sack-with-cat')).toBe(18);
    expect(said(look(content, start).events)).toEqual(['The needle says 10 kilos.']);

    const more = { ...start, inventory: { ...start.inventory, carried: ['guitar', 'string', 'flyer'] } };
    expect(said(look(content, more).events)).toEqual(['The needle says 11 kilos.']);
    const empty = { ...start, inventory: { ...start.inventory, carried: [] } };
    expect(said(look(content, empty).events)).toEqual(['The needle says 7 kilos.']);
    expect(toSave(more).stats?.['weight']).toBe(7);
  });

  it('a changeStat changes its own part and reports the whole', () => {
    const content = game([{ changeStat: 'weight', by: 2 }]);
    const { state, events } = look(content, newGame(content));
    expect(state.stats.weight).toBe(9);
    expect(events.filter((e) => e.type === 'statChanged')).toEqual([
      { type: 'statChanged', stat: 'weight', value: 12 },
      { type: 'statChanged', stat: 'sack-with-cat', value: 20 },
    ]);
  });

  it('the content check refuses unknown items, amounts that are not numbers and one on a sum', () => {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats = [
      { id: 'fame', name: 'Fame', start: 0 },
      { id: 'a', name: 'A', start: 1, plusCarried: { guitar: 'heavy', nope: 2 } },
      { id: 'b', name: 'B', sumOf: ['a'], plusCarried: { guitar: 1 } },
      { id: 'c', name: 'C', start: 0, plusCarried: ['guitar'] },
    ];
    expect(validateContent(copy).map((p) => `${p.field}: ${p.message}`)).toEqual([
      'stats[1].plusCarried.guitar: must be a number',
      'stats[1].plusCarried.nope: "nope" is not a known item',
      'stats[2].plusCarried: is left out of a stat that is the sum of other stats: give it to one of its parts',
      'stats[3].plusCarried: must be an object',
    ]);
  });
});

describe("the Co-op's scale", () => {
  const content = loadContent();
  const carrying = (carried: string[]) => {
    const state = newGame(content);
    return { ...state, inventory: { ...state.inventory, carried } };
  };

  it('weighs the cat with everything he carries, and the sack counts him and his bag', () => {
    expect(statValue(content, carrying([]), 'weight')).toBe(7);
    expect(statValue(content, carrying(['pumpkin', 'incognito-glasses']), 'weight')).toBe(11);
    expect(statValue(content, carrying(['sardine-tin', 'milk-bottle', 'pumpkin']), 'weight')).toBe(13.9);
    expect(statValue(content, carrying(['sugar-doughnut']), 'weight')).toBe(7.1);
    expect(statValue(content, carrying(['sugar-doughnut', 'pumpkin', 'sardine-tin']), 'weight')).toBe(12);
    const sack = { ...carrying(['pumpkin']), stats: { ...carrying([]).stats, 'sack-weight': 9 } };
    expect(statValue(content, sack, 'sack-with-cat')).toBe(20);
  });
});

describe('climbing into the cheese sack', () => {
  const content = loadContent();
  const sack = content.rooms['co-op']!.hotspots.find((h) => h.id === 'cheese-sack')!;

  /** Climbs into the sack carrying `carried`: the lines said and the room it ends in. */
  function climb(carried: string[], hotspot = 'cheese-sack') {
    const begun = startState(content, { act: '3', room: 'co-op' });
    if ('problem' in begun) throw new Error(begun.problem);
    const met = meeting(content, begun.state, [...(sack.presentWhen ?? []), { flag: 'sack-seen' }]);
    let state: GameState = { ...met, stats: { ...met.stats, 'sack-weight': 8 }, inventory: { ...met.inventory, carried } };
    const events = [];
    let step = apply(content, state, { type: 'activate', hotspot });
    events.push(...step.events);
    for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
    }
    state = step.state;
    return { lines: said(events), room: state.room, state, events };
  }

  it('the scale says what the cat weighs with everything he carries', () => {
    expect(climb([], 'floor-scale').lines).toEqual(['Seven kilos. Seven kilos of pure musician.']);
    expect(climb(['pumpkin', 'incognito-glasses'], 'floor-scale').lines).toEqual(['11 kilos. Seven of them pure musician.']);
  });

  it('weighs the cat with his pockets: light, over, then twenty on the nose', () => {
    expect(climb([]).lines).toContain('Right, on the scale with you... 15. Light. STILL light!');
    expect(climb(['sardine-tin', 'milk-bottle', 'pumpkin']).lines).toContain(
      'Right, on the scale with you... 21.9?! OVER! Twenty, I said. Twenty!',
    );
    expect(climb(['sardine-tin', 'pumpkin']).lines).toContain('Right, on the scale with you... 19.9. Light. STILL light!');
    const right = climb(['sugar-doughnut', 'pumpkin', 'sardine-tin']);
    expect(right.lines).toContain('Right, on the scale with you... 20...');
    expect(right.room).toBe('bark-flat');
  });

  it('only makes twenty with the doughnut in his pockets', () => {
    // Every set of the Co-op's weighed items that tips the sack to exactly twenty has the doughnut in it,
    // so the cat always takes it up to Bark's flat, where he needs it for the guitar.
    const weighed = ['pumpkin', 'milk-bottle', 'sardine-tin', 'sugar-doughnut'];
    const sets = Array.from({ length: 1 << weighed.length }, (_, mask) => weighed.filter((_, i) => mask & (1 << i)));
    const twenty = sets.filter((carried) => {
      const state = newGame(content);
      const packed = { ...state, stats: { ...state.stats, 'sack-weight': 8 }, inventory: { ...state.inventory, carried } };
      return statValue(content, packed, 'sack-with-cat') === 20;
    });
    expect(twenty).toEqual([['pumpkin', 'sardine-tin', 'sugar-doughnut']]);
    // In whatever order he picked them up, the fractions add up to exactly twenty.
    for (const order of [['sugar-doughnut', 'pumpkin', 'sardine-tin'], ['pumpkin', 'sugar-doughnut', 'sardine-tin'], ['sardine-tin', 'pumpkin', 'sugar-doughnut']]) {
      const state = newGame(content);
      expect(statValue(content, { ...state, stats: { ...state.stats, 'sack-weight': 8 }, inventory: { ...state.inventory, carried: order } }, 'sack-with-cat')).toBe(20);
    }
    for (const carried of twenty) expect(carried).toContain('sugar-doughnut');
    expect(climb(['sardine-tin', 'pumpkin']).room).toBe('co-op');
  });

  // Alex 2026-12-21: the ride is heard in the dark, and a click gets the cat out of the sack,
  // which lies on the floor in the middle of Bark's flat.
  it('rides in the dark to Bark\'s flat, and the cat climbs out when the player says so', () => {
    const ride = climb(['sardine-tin', 'pumpkin', 'sugar-doughnut']);
    expect(ride.room).toBe('bark-flat');
    expect(ride.lines.slice(-4)).toEqual(['Ouch!', "What's that?", 'Nothing.', "I think I'm safe. I can get out."]);
    expect(ride.state.fade).toBe('black');
    // Said by the cat, not asked on a card (Alex 2026-12-26).
    expect(ride.state.prompting).toMatchObject({ text: "I think I'm safe. I can get out.", spoken: true });
    expect(ride.state.prompting?.options.map((o) => o.text)).toEqual(['Climb out of the sack']);
    expect(ride.events.filter((e) => e.type === 'faded').map((e) => (e as { fade: string }).fade)).toEqual(['out']);

    let step = apply(content, ride.state, { type: 'answer', option: 0 });
    const events = [...step.events];
    for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
    }
    expect(events.find((e) => e.type === 'faded')).toMatchObject({ fade: 'in' });
    expect(step.state.fade).toBeUndefined();
    expect(said(events)[0]).toBe('Cheddar in my ears. Worth it.');
    const bag = content.rooms['bark-flat']!.hotspots.find((h) => h.id === 'cheese-sack')!;
    expect(bag.presentWhen).toEqual([{ flag: 'sack-delivered' }]);
    expect(step.state.flags['sack-delivered']).toBe(true);
  });
});
