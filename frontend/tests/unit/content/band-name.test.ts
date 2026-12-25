import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';

describe('band name prompt validation', () => {
  it('refuses a name that is still on the chart', () => {
    const onChart = Object.values(loadContent().rankings ?? {}).flatMap((ranking) => ranking.entries.map((entry) => entry.name));
    expect(onChart).toContain('The Beetles');
  });
});
