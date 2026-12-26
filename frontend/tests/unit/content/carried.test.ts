import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame, statValue } from '../../../src/domain';
import { startState } from '../../../src/app/draft';
import { apply, meeting } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

// Progress spec: "Stats that add what is carried" (schema 1.93): a stat's `plusCarried` adds, for
// each item the player carries now, that item's number, e.g. his weight on a scale.

const said = (events: { type: string }[]) => events.flatMap((e) => (e.type === 'said' ? [(e as unknown as { line: string }).line] : []));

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
  const sack = hotspotIn(content, 'co-op', 'cheese-sack');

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
    const [alone, laden] = hotspotIn(content, 'co-op', 'floor-scale').interactions;
    expect(climb([], 'floor-scale').lines).toEqual(linesOf(alone));
    expect(linesOf(laden)[0]).toContain('{stat:weight}');
    expect(climb(['pumpkin', 'incognito-glasses'], 'floor-scale').lines).toEqual(linesOf(laden).map((l) => l.replace('{stat:weight}', '11')));
  });

  it('weighs the cat with his pockets: light, over, then twenty on the nose', () => {
    /** The Co-op worker's reading of the scale in the interaction `it`, at `kilos`. */
    const reading = (it: (typeof sack.interactions)[number], kilos: string) => {
      const line = linesOf(it).find((l) => l.includes('{stat:sack-with-cat}'))!;
      return line.replace('{stat:sack-with-cat}', kilos);
    };
    const light = having(sack.interactions, { flag: 'sack-seen' });
    const over = having(sack.interactions, { stat: 'sack-with-cat', atLeast: 21 });
    const exact = having(sack.interactions, { set: 'sack-delivered' });
    expect(climb([]).lines).toContain(reading(light, '15'));
    expect(climb(['sardine-tin', 'milk-bottle', 'pumpkin']).lines).toContain(reading(over, '21.9'));
    expect(climb(['sardine-tin', 'pumpkin']).lines).toContain(reading(light, '19.9'));
    const right = climb(['sugar-doughnut', 'pumpkin', 'sardine-tin']);
    expect(right.lines).toContain(reading(exact, '20'));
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
    const { effects } = having(content.rooms['bark-flat']!.onStart, { flag: 'sack-delivered' });
    const prompt = effects.findIndex((e) => 'prompt' in e);
    const inTheDark = linesOf(effects.slice(0, prompt));
    // The prompt's one option makes its text the last line said.
    expect(ride.lines.slice(-inTheDark.length - 1)).toEqual([...inTheDark, ride.state.prompting?.text]);
    expect(ride.state.fade).toBe('black');
    // Said by the cat, not asked on a card (Alex 2026-12-26).
    expect(ride.state.prompting).toMatchObject({ spoken: true });
    expect(ride.state.prompting?.options).toHaveLength(1);
    expect(ride.events.filter((e) => e.type === 'faded').map((e) => (e as { fade: string }).fade)).toEqual(['out']);

    let step = apply(content, ride.state, { type: 'answer', option: 0 });
    const events = [...step.events];
    for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
    }
    expect(events.find((e) => e.type === 'faded')).toMatchObject({ fade: 'in' });
    expect(step.state.fade).toBeUndefined();
    expect(said(events)[0]).toBe(linesOf(effects.slice(prompt + 1))[0]);
    const bag = content.rooms['bark-flat']!.hotspots.find((h) => h.id === 'cheese-sack')!;
    expect(bag.presentWhen).toEqual([{ flag: 'sack-delivered' }]);
    expect(step.state.flags['sack-delivered']).toBe(true);
  });
});
