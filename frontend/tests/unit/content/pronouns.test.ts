// Dialogue spec, "Everyone's pronouns" (schema 1.87): a character's `pronouns` is he, she or they.
import { describe, expect, it } from 'vitest';

describe("a character's pronouns (schema 1.87)", () => {
  it("gives every character in the game's content pronouns", async () => {
    const characters = (await import('../../../src/content/characters.json')).default.characters as {
      id: string;
      pronouns?: string;
    }[];
    expect(characters.filter((c) => c.pronouns === undefined).map((c) => c.id)).toEqual([]);
  });
});
