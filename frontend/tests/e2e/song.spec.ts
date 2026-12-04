import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { clickHotspot, content, continueGame, game, hotspot, inventoryItem, seedSave, useItemOn } from './play';

// Acceptance tests for openspec/specs/worlds/spec.md, "A song from the dream": what the cat came
// across turns up in the dream, he picks four, and the song composed from them, by the AI or
// without it by the game, is the one he sings on the stage.

/** The song's candidates in a dream from the Holding Pen alone: the dog, then the essentials. */
const CANDIDATES = [/^bark anthony$/i, /^song master$/i, /^coach$/i, /^guitar$/i];

/** In the dream the night the dog sang the cat's song, with nothing else come across. */
async function dreaming(page: Page): Promise<void> {
  await seedSave(page, {
    room: 'dream',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'dream-open': true, 'dog-sang-first': true },
    journey: { left: { street: { room: 'bathroom' } }, gathered: ['same-song'] },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });
}

/** Picks the four candidates: each shows as picked until the last, which asks for the song. */
async function pickFour(page: Page): Promise<void> {
  for (const name of CANDIDATES.slice(0, -1)) {
    await clickHotspot(page, name);
    await expect(hotspot(page, name)).toHaveAttribute('aria-pressed', 'true');
  }
  await clickHotspot(page, CANDIDATES.at(-1)!);
}

test('The song is composed from the picks', async ({ page }) => {
  // Requirement: A song from the dream. The characters and things the cat came across stand in
  // the dream; he picks four, the AI composes the song from them, and he sings it.
  test.slow();
  const asked: { picks: { id: string; name: string }[] }[] = [];
  await page.route('**/song/compose', (route) => {
    asked.push(route.request().postDataJSON());
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ lines: ['A dog sang my song', 'a coach took me along', 'the Song Master said', 'a guitar in my head'] }),
    });
  });
  await dreaming(page);
  const song = page.getByRole('region', { name: 'Your song' });
  await expect(song).toContainText('Pick 4 to sing about');
  await pickFour(page);
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  expect(asked.map((body) => body.picks.map((p) => p.id))).toEqual([['rival', 'song-master', 'coach', 'guitar']]);
  await expect(game(page)).toHaveAttribute('data-say', '"A dog sang my song / a coach took me along"', { timeout: 30_000 });
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
  // The candidates leave, and the dog stays in the dream.
  await expect(hotspot(page, CANDIDATES[1]!)).toHaveCount(0);
  await expect(hotspot(page, content.dreamSong)).toHaveCount(1);
  await page.screenshot({ path: test.info().outputPath('dream-sung.png') });
});

test('Without the AI, the game composes the song', async ({ page }) => {
  // Requirement: A song from the dream. With no song from the AI, the game composes one from the
  // picks itself, naming them, and the story goes on.
  test.slow();
  // The backend's answer with no song from the model (its budget spent, or the model down).
  await page.route('**/song/compose', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"lines":null}' }),
  );
  await dreaming(page);
  await pickFour(page);
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-say', /Bark Anthony/, { timeout: 30_000 });
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
});

test('The dreamed song is sung on the stage', async ({ page }) => {
  // Requirement: A song from the dream. On the stage the cat sings the song he composed.
  test.slow();
  await seedSave(page, {
    room: 'holding-pen',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'dream-open': true, 'dog-sang-first': true, 'wrote-song': true },
    journey: { left: {}, gathered: ['same-song'] },
    inventory: { items: ['guitar', 'own-song'], pickedUp: [] },
    song: { picks: ['rival', 'song-master', 'coach', 'guitar'], lines: ['Line one of mine', 'line two of mine'] },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-cue', 'off');
  await useItemOn(page, content.ownSong, /^stage$/i);
  await expect(game(page)).toHaveAttribute('data-say', '"Line one of mine / line two of mine"', { timeout: 60_000 });
});
