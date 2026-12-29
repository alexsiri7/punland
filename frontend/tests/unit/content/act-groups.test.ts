import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { actsHolding, itemActs } from '../../../src/domain';

// Scenes spec, "Dev mode's lists by act": which acts an item or a place is of, from the content.

describe('acts', () => {
  it('works out the acts of an item, and of conditions', () => {
    const game = loadContent();
    const every = game.acts.length;
    const items = itemActs(game);
    expect([...items.get('pumpkin')!]).toEqual(['2', '3']);
    // Picked up whatever the act.
    expect(items.get('map')!.size).toBe(every);
    expect(actsHolding(game, []).size).toBe(every);
    expect([...actsHolding(game, [{ act: '3' as never }, { flag: 'x' }])]).toEqual(['3']);
    expect(actsHolding(game, [{ not: { act: '3' as never } }]).size).toBe(every - 1);
  });
});
