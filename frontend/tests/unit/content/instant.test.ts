import { afterEach, describe, expect, it } from 'vitest';
import type { Content } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { validatePinPictures } from '../../../src/assets/pictures';
import { pictureFiles } from '../support/files';

// Instant photos (schema 1.98, presentation/ui/instant.ts): an item with a `photo` is shown over
// the game as a print when it goes into the bag (Starchy's camera clicks in Act 3), and again
// when the player inspects it.

describe('instant photos', () => {
  afterEach(() => document.body.replaceChildren());

  it("gives a print for each of Starchy's camera clicks in Act 3", () => {
    const content = loadContent();
    const gives = (room: string) =>
      JSON.stringify(content.rooms[room]).match(/"give":"photo-[a-z-]+"/g)?.map((g) => g.slice(8, -1)) ?? [];
    expect(gives('flat')).toEqual(['photo-old-page', 'photo-paw-print']);
    expect(gives('bark-flat')).toEqual(['photo-fridge', 'photo-cuffs', 'photo-notepad', 'photo-bark-print']);
    expect(validatePinPictures(content, pictureFiles)).toEqual([]);
  });

  it('reports a photo that is not under public/', () => {
    const content = loadContent();
    const broken = {
      ...content,
      items: { ...content.items, 'photo-x': { name: 'X', noUse: '', photo: 'pictures/nowhere/x.webp' } },
    } as Content;
    expect(validatePinPictures(broken, pictureFiles)).toContainEqual(
      expect.objectContaining({ field: 'items.photo-x.photo' }),
    );
  });
});
