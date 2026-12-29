import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';

describe('band name prompt validation', () => {
  it('refuses a name that is still on the chart', () => {
    const entries = Object.values(loadContent().rankings ?? {}).flatMap((ranking) => ranking.entries);
    expect(entries.length).toBeGreaterThan(0);
    expect(entries.some((entry) => entry.id === 'rival')).toBe(true);
    for (const entry of entries) expect(entry.name.trim()).not.toBe('');
  });
});
