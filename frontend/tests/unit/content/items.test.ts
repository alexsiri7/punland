import { describe, expect, it } from 'vitest';
import { models } from '../../../src/assets/registry';
import { loadContent } from '../../../src/content';

// Items are content data: adding one must not need a code change. The content validator checks
// the item file (content.test.ts); this checks each item has its icon and 3D object model (progress spec, "Story as content"),
// or, an instant photo, its picture.

const icons = import.meta.glob('../../../public/items/*.svg', { eager: true, query: '?raw', import: 'default' });
const { items, start } = loadContent();

describe('item content', () => {
  it('starts a new game with the broken guitar', () => {
    expect(start.items).toContain('broken-guitar');
  });

  it('maps lesson-flyer to object/flyer', () => {
    expect(items['lesson-flyer']?.model).toBe('object/flyer');
  });

  // An instant photo (schema 1.98) shows its picture in the bag, not an icon or a model.
  const things = Object.entries(items).filter(([, item]) => item.photo === undefined);

  it.each(things.map(([id]) => id))('has an icon for %s', (id) => {
    expect(Object.keys(icons)).toContain(`../../../public/items/${id}.svg`);
  });

  it.each(things)('has an object model in the registry for %s', (id, item) => {
    const modelId = item.model ?? `object/${id}`;
    expect(models[modelId]?.kind).toBe('object');
  });

  it('gives Starchy\'s instant photos their pictures', () => {
    const photos = Object.entries(items).filter(([, item]) => item.photo !== undefined);
    expect(photos.map(([id]) => id)).toEqual(expect.arrayContaining(['photo-paw-print', 'photo-bark-print', 'photo-fridge']));
    for (const [, item] of photos) expect(item.photo).toMatch(/^pictures\/[a-z0-9-]+\/[a-z0-9-]+\.webp$/);
  });
});
