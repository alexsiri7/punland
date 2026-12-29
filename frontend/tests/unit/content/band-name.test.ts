import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { checkNewBandName, validateBandName } from '../../../src/domain';

describe('band name prompt validation', () => {
  it('refuses the chart act the engine reserves', () => {
    const entries = Object.values(loadContent().rankings ?? {}).flatMap((ranking) => ranking.entries);
    const beetles = entries.find((entry) => entry.id === 'the-beetles');
    expect(beetles, 'ranking entry "the-beetles"').toBeDefined();
    expect(validateBandName(beetles!.name).ok).toBe(true);
    expect(checkNewBandName(beetles!.name).ok).toBe(false);
  });
});
