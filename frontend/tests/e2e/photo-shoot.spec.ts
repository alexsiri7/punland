import { expect, test } from './fixtures';
import {
  clickHotspot,
  continueGame,
  game,
  having,
  hotspotIn,
  hotspotNamed,
  linesOf,
  promptOf,
  seedSave,
  skipLines,
} from './play';

// Acceptance test for openspec/specs/worlds/spec.md ("A band photo shoot"): the photo place's
// camera asks before a shoot, the band shows up and poses, and the shoot is a post (schema 1.73).

test('The camera asks for a photo shoot, and the band shows up and poses for it', async ({ page }) => {
  // Requirement: A band photo shoot.
  test.slow();
  await seedSave(page, {
    room: 'photo-booth',
    act: '2',
    goals: [],
    flags: { 'page-made': true },
    week: 1,
    day: 2,
    weekStartDay: 0,
    band: [
      { character: 'bob-marrow', instrument: 'ukulele' },
      { character: 'elvis-parsley', instrument: 'vocals' },
      { character: 'jimi-hendricks', instrument: 'lead-guitar' },
    ],
    stats: { followers: 42, musicians: 3, practice: 0, instruments: 1 },
    stamps: { joined: { 'bob-marrow': { step: 0, day: 1 }, 'elvis-parsley': { step: 0, day: 1 }, 'jimi-hendricks': { step: 0, day: 1 } } },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'photo-booth');
  await skipLines(page);
  await expect(page.locator('[data-hotspot="shoot-bob-marrow"]')).toHaveCount(0);

  const camera = hotspotNamed('photo-booth', 'camera');
  const shootPrompt = promptOf(having(hotspotIn('photo-booth', 'camera').interactions, { bandSize: { atLeast: 1 } }));
  const shootYes = shootPrompt.options[0]!;
  const shootNo = shootPrompt.options[1]!;
  const shootLines = linesOf(shootYes).map((l) => l.replaceAll('{band}', 'the band'));
  await clickHotspot(page, camera);
  const ask = page.getByRole('dialog', { name: shootPrompt.prompt });
  await expect(ask).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: 'test-results/photo-shoot-ask.png' });

  // Not now: nothing happens, and the band doesn't come.
  await ask.getByRole('button', { name: shootNo.text }).click();
  await expect(ask).toBeHidden();
  await expect(page.locator('[data-hotspot="shoot-bob-marrow"]')).toHaveCount(0);

  await clickHotspot(page, camera);
  await expect(ask).toBeVisible({ timeout: 15_000 });
  await ask.getByRole('button', { name: shootYes.text }).click();
  await expect(ask).toBeHidden();
  // The band is in the picture, Paws in the middle with his guitar.
  await expect(game(page)).toHaveAttribute('data-say', shootLines[0]!, { timeout: 15_000 });
  // Each flash brings out an instant print of the band as it stands.
  await expect(game(page)).toHaveAttribute('data-photo', 'snap', { timeout: 40_000 });
  const print = page.locator('.instant-print');
  await expect(print).toBeVisible();
  await expect(print.locator('img')).toHaveAttribute('src', /^data:image\/jpeg/);
  await page.screenshot({ path: 'test-results/photo-shoot-band.png' });
  await expect(game(page)).toHaveAttribute('data-say', shootLines[shootLines.length - 1]!, { timeout: 40_000 });
  await page.screenshot({ path: 'test-results/photo-shoot-posted.png' });
});
