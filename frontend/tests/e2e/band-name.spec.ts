import { expect, test } from './fixtures';
import {
  bundleUrl,
  clickHotspot,
  continueGame,
  game,
  hotspotIn,
  lighthouse,
  linesOf,
  seedSave,
  serveBundle,
  skipLines,
} from './play';

// Acceptance tests for openspec/specs/progress/spec.md ("Naming the band", "Band name substitution
// and context") and openspec/specs/worlds/spec.md ("Songs written count and onWritten") — schema 1.50 (#602).

test('Naming and renaming the band on the feed banner persists across reload', async ({ page }) => {
  // Requirement: Naming the band & Band name substitution and context.
  test.slow();
  await seedSave(page, {
    room: 'feed',
    act: '2',
    goals: [],
    // The page is already made: its first visit adds the opening's followers.
    flags: { 'page-made': true },
    stats: { followers: 42, musicians: 0, practice: 0, instruments: 0 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'feed');
  // The band page's own lines, as it opens, hold the input until they are over.
  await skipLines(page);
  const banner = page.locator('[data-band-banner]');
  await expect(banner).toHaveAttribute('data-banner-text', 'the band');
  await expect(banner).toHaveAttribute('data-banner-sub', '42 FOLLOWERS · 0 POSTS');

  // Click directly on the 3D `[BAND NAME]` banner on the feed canvas (pointer-through hits canvas).
  const box = await banner.boundingBox();
  expect(box).not.toBeNull();
  const clickBanner = () => page.mouse.click(box!.x + box!.width / 2, box!.y + box!.height / 2);
  await clickBanner();

  const dialog = page.getByRole('dialog', { name: 'Name your band' });
  await expect(dialog).toBeVisible();

  // Reject empty / whitespace-only name.
  const input = dialog.getByRole('textbox', { name: 'Band name' });
  await input.fill('   ');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog.getByRole('alert')).toContainText('Enter a band name');
  await expect(dialog).toBeVisible();

  // Save a valid trimmed band name.
  await input.fill('  The Alley Cats  ');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toBeHidden();

  await expect(game(page)).toHaveAttribute('data-band-name', 'The Alley Cats');
  await expect(banner).toHaveAttribute('data-banner-text', 'The Alley Cats');

  // Looking at the Band page fence now uses the `{bandNamed: true}` branch and `{band}` substitution.
  const namedPageLine = linesOf((hotspotIn('feed', 'page').interactions as { when?: unknown }[]).find((i) => !i.when))[0]!.replaceAll(
    '{band}',
    'The Alley Cats',
  );
  const pageHotspot = page.locator('[data-hotspot="page"]');
  const pageBox = await pageHotspot.boundingBox();
  expect(pageBox).not.toBeNull();
  await page.mouse.click(pageBox!.x + pageBox!.width * 0.5, pageBox!.y + pageBox!.height * 0.75);
  await expect(game(page)).toHaveAttribute('data-say', namedPageLine, { timeout: 15_000 });

  // Reload and Continue -> band name persists.
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'feed');
  await expect(game(page)).toHaveAttribute('data-band-name', 'The Alley Cats');

  // Renaming later is allowed.
  const boxAfter = await banner.boundingBox();
  expect(boxAfter).not.toBeNull();
  await page.mouse.click(boxAfter!.x + boxAfter!.width / 2, boxAfter!.y + boxAfter!.height / 2);
  const renameDialog = page.getByRole('dialog', { name: 'Rename your band' });
  await expect(renameDialog).toBeVisible();
  const renameInput = renameDialog.getByRole('textbox', { name: 'Band name' });
  await expect(renameInput).toHaveValue('The Alley Cats');
  await renameInput.fill('Purr Fighters');
  await renameDialog.getByRole('button', { name: 'Save' }).click();
  await expect(renameDialog).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-band-name', 'Purr Fighters');
});

test('nameBand content effect opens the same band-name prompt and runs trailing effects', async ({ page }) => {
  // Requirement: Naming the band (content effect `nameBand`).
  test.slow();
  const namedBundle = lighthouse((json) => {
    json['content/rooms/jetty.json'].hotspots[0] = {
      ...json['content/rooms/jetty.json'].hotspots[0],
      name: 'Signpost',
      verb: 'Name',
      interactions: [
        {
          verb: 'look',
          effects: [{ nameBand: true }, { say: 'All hail {band}!' }],
        },
      ],
    };
  });

  await serveBundle(page, 'lighthouse', namedBundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');

  await clickHotspot(page, /signpost/i);
  const dialog = page.getByRole('dialog', { name: 'Name your band' });
  await expect(dialog).toBeVisible({ timeout: 15_000 });

  await dialog.getByRole('textbox', { name: 'Band name' }).fill('Harbour Cats');
  await dialog.getByRole('button', { name: 'Save' }).click();
  await expect(dialog).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-band-name', 'Harbour Cats');
  await expect(game(page)).toHaveAttribute('data-say', 'All hail Harbour Cats!');
});
