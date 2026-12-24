import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';

// Scenes spec, "Music and sound": a room plays its music and ambience, a `music` effect changes the
// music until the room changes, a `sound` effect plays a one-shot, and the player can mute it all.

describe('room soundscape coverage', () => {
  it('wires music or ambience into every playable room', () => {
    const builtIn = loadContent();
    const silent = Object.entries(builtIn.rooms)
      .filter(([, room]) => !room.music && !room.ambience)
      .map(([id]) => id);
    expect(silent).toEqual([]);
  });
});
