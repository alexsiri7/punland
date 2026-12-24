import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../../src/content';
import { contentFiles as files } from './files';

// Models spec, "Interactions fit what they reach" (#500, schema 1.41): the player acts out an
// interaction: its `clip`, else `look` for a look and a reach by height for a pickup or a use,
// each as long as the model's clip, the prop showing once the hand meets it; and hand-overs.

type Json = Record<string, any>;
const HIGH_STREET = 'content/rooms/high-street.json';

describe('interaction clips in content', () => {
  it('reads a knock on the flat door and the guitar given to Mr P. Ano', () => {
    expect(validateContent(files)).toEqual([]);
    const loaded = loadContent(files);
    const flat = loaded.rooms['high-street']!.hotspots.find((h) => h.id === 'flat-door')!;
    expect(flat.interactions.map((i) => i.clip)).toContain('knock');
    const owner = loaded.rooms['music-shop']!.hotspots.find((h) => h.id === 'shop-owner')!;
    expect(owner.interactions.find((i) => i.item === 'broken-guitar')?.clip).toBe('give');
  });

  it('refuses a clip that is not an interaction clip', () => {
    const copy = structuredClone(files);
    (copy[HIGH_STREET] as Json).hotspots.find((h: Json) => h.id === 'flat-door').interactions[0].clip = 'dance';
    expect(validateContent(copy)).toContainEqual({
      file: HIGH_STREET,
      field: expect.stringMatching(/^hotspots\[\d+\]\.interactions\[0\]\.clip$/),
      message: expect.stringMatching(/^must be one of "knock", "open_door", "give", "take", "reach_high", "reach_mid", "pickup", "use", "point", "look"$/),
    });
  });
});
