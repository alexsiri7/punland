import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { gameFacts, newGame } from '../../src/domain';
import { LATEST_SONG_LINE_MAX, LATEST_SONG_LINES } from '../../src/domain/dialogue';
import { files } from './fixtures/content';

// Play-test 2026-12-12: the Song Master's advice was generic. A turn tells the backend the newest
// song (its lines, the memories it is about and its score) so the character judges that song.
describe('the newest song in a turn', () => {
  const content = loadContent(files);

  it('is left out before the first song', () => {
    expect(gameFacts(content, newGame(content)).latest_song).toBeUndefined();
  });

  it('carries the lines, the memories by name and the score, cut to fit', () => {
    const long = 'la '.repeat(60);
    const state = {
      ...newGame(content),
      songsWritten: 1,
      song: {
        picks: [],
        lines: [long, ...Array.from({ length: 10 }, (_, i) => `line ${i}`)],
        memories: ['not-a-memory'],
        score: 4,
      },
    };
    const song = gameFacts(content, state).latest_song!;
    expect(song.lines).toHaveLength(LATEST_SONG_LINES);
    expect(song.lines[0]).toHaveLength(LATEST_SONG_LINE_MAX);
    expect(song.about).toEqual(['not-a-memory']);
    expect(song.score).toBe(4);
  });
});
