import { expect, test } from './fixtures';
import { clickHotspot, content, continueGame, game, hotspotNamed, seedSave } from './play';

// Acceptance tests for openspec/specs/scenes/spec.md, "Singing along": the stadium's crowd sings
// with the cat, and sings the chorus back as the camera pulls back over the whole stadium.

test('The stadium sings along', async ({ page }) => {
  // Requirement: Singing along. The crowd sings with the cat, also once the camera has pulled back.
  test.slow();
  await seedSave(page, {
    room: 'stadium',
    act: '4-band',
    goals: [],
    stats: content.newStats,
    flags: {},
    journey: { left: {}, gathered: [] },
    inventory: { items: ['guitar'], pickedUp: [] },
    song: {
      picks: ['rival', 'song-master', 'coach', 'guitar'],
      lines: ['Line one of mine', 'line two of mine', 'And the last line', 'the crowd sings back'],
    },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 30_000 });
  await clickHotspot(page, hotspotNamed('stadium', 'stage'));
  await expect(game(page)).toHaveAttribute('data-say', '"Line one of mine / line two of mine"', { timeout: 60_000 });
  await expect(game(page)).toHaveAttribute('data-clips', /(^| )crowd:sing( |$)/);
  // The last verse comes back from the crowd as the camera pulls back, and it sings on.
  await expect(game(page)).toHaveAttribute('data-say', '"And the last line / the crowd sings back"', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-clips', /(^| )crowd:sing( |$)/);
});
