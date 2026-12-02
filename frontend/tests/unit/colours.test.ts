import { describe, expect, it } from 'vitest';
import { CHARACTER_COLOURS, PLAYER_COLOUR, speakerColour } from '../../src/presentation/ui/colours';
import { content } from './fixtures/content';

describe('speaker colours', () => {
  it("gives each character its own colour, by its place in the content, and the player the UI's white", () => {
    const ids = Object.keys(content.characters);
    expect(speakerColour(content, 'player')).toBe(PLAYER_COLOUR);
    expect(ids.map((id) => speakerColour(content, id))).toEqual(ids.map((_, i) => CHARACTER_COLOURS[i % CHARACTER_COLOURS.length]));
    expect(new Set(ids.slice(0, CHARACTER_COLOURS.length).map((id) => speakerColour(content, id))).size).toBe(Math.min(ids.length, CHARACTER_COLOURS.length));
    expect(speakerColour(content, 'nobody')).toBe(PLAYER_COLOUR);
  });
});
