// Dialogue spec, "Everyone's pronouns" (schema 1.86): a character's `pronouns` is he, she or they.
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { files } from './fixtures/content';

const cloneFiles = (): Record<string, any> => structuredClone(files) as Record<string, any>;

describe("a character's pronouns (schema 1.86)", () => {
  it('keeps he, she or they on the character', () => {
    const copy = cloneFiles();
    copy['content/characters.json'].characters[0].pronouns = 'she';
    expect(validateContent(copy)).toEqual([]);
    const id = copy['content/characters.json'].characters[0].id;
    expect(loadContent(copy).characters[id]?.pronouns).toBe('she');
  });

  it('refuses anything else', () => {
    const copy = cloneFiles();
    copy['content/characters.json'].characters[0].pronouns = 'female';
    const issues = validateContent(copy);
    expect(issues.some((i) => i.field.endsWith('pronouns') && i.message.includes('"they"'))).toBe(true);
  });

  it("gives every character in the game's content pronouns", async () => {
    const characters = (await import('../../src/content/characters.json')).default.characters as {
      id: string;
      pronouns?: string;
    }[];
    expect(characters.filter((c) => c.pronouns === undefined).map((c) => c.id)).toEqual([]);
  });
});
