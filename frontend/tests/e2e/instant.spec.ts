import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, hotspotNamed, itemNamed, openInventory, seedSave } from './play';

// Acceptance test for instant photos (schema 1.98, Alex 2026-12-21: "When Starchy takes a picture,
// we should see the instax on screen, and it goes into the inventory").

test("Starchy's photo of the paw print comes out as an instant print and goes into the bag", async ({ page }) => {
  // Requirement: an item with a photo is shown over the game as a print as it goes into the bag.
  test.slow();
  await seedSave(page, {
    room: 'high-street',
    act: '3',
    goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station'],
    addedGoals: ['find-out', 'clear-name', 'play-prime-slot'],
    flags: { 'ending-looks': true, 'first-show-played': true, 'crime-scene-entered': true, 'song-lesson': true },
    inventory: { items: ['guitar', 'map', 'cop-keys'], pickedUp: [] },
    stats: { 'music-quality': 60, lyrics: 60, money: 20, followers: 0 },
  } as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'high-street');
  await clickHotspot(page, hotspotNamed('high-street', 'police-tape'));
  await expect(game(page)).toHaveAttribute('data-scene', 'flat', { timeout: 30_000 });
  await clickHotspot(page, hotspotNamed('flat', 'beet-print'));
  await expect(game(page)).toHaveAttribute('data-photo', 'pictures/detectives-office/paw-print.webp', { timeout: 30_000 });
  const printName = itemNamed('photo-paw-print');
  const print = page.getByRole('dialog', { name: printName });
  await expect(print).toBeVisible();
  await page.waitForTimeout(3000);
  await page.screenshot({ path: '/tmp/punland-instant-print.png' });
  await print.getByRole('button', { name: 'Into the bag' }).click();
  await expect(game(page)).toHaveAttribute('data-photo', '');
  await openInventory(page);
  await expect(page.getByRole('button', { name: printName }).first()).toBeVisible();
  await page.screenshot({ path: '/tmp/punland-instant-bag.png' });
});
