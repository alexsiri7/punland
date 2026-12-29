import { expect, test } from './fixtures';
import { clickHotspot, content, continueGame, game, hotspotNamed, seedSave, talkTo } from './play';

// Acceptance tests for Greenroom Park — the physical, walkable Online Musicians' Hangout
// accessed from the Phone Home Screen (`phone-map`).

test.slow();
test.use({ actionTimeout: 15_000 });

test('Phone Home Screen opens Greenroom Park and returns via the Phone signpost', async ({ page }) => {
  await seedSave(page, {
    room: 'phone-map',
    act: '2',
    goals: ['make-page'],
    // Greenroom Park is on the phone once a band is wanted.
    addedGoals: ['prime-slot', 'recruit-one'],
    bandName: 'The Whiskers',
    stats: { ...content.newStats, 'music-quality': 420 },
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'phone-map');
  await expect(game(page)).toHaveAttribute('data-world', 'online');

  // No floating Greenroom list-modal HUD button anymore.
  await expect(page.locator('.hangout-toggle')).toHaveCount(0);

  // Open Greenroom Park from the Phone Home Screen tile.
  await clickHotspot(page, hotspotNamed('phone-map', 'greenroom'));
  await expect(game(page)).toHaveAttribute('data-scene', 'greenroom');

  // Phone signpost returns cleanly to the Phone Home Screen.
  await clickHotspot(page, hotspotNamed('greenroom', 'phone'));
  await expect(game(page)).toHaveAttribute('data-scene', 'phone-map');
});

test('Greenroom Park shows qualitative musician cards and recruits approaching musicians in-world', async ({
  page,
}) => {
  await seedSave(page, {
    room: 'greenroom',
    act: '2',
    goals: ['make-page'],
    bandName: 'The Whiskers',
    stats: { ...content.newStats, 'music-quality': 420 },
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'greenroom');
  await expect(game(page)).toHaveAttribute('data-world', 'online');
  await expect(page.locator('.hangout-toggle')).toHaveCount(0);

  // Clicking a non-approaching musician (Hare Styles) opens their compact card with qualitative pills (zero digits).
  await talkTo(page, hotspotNamed('greenroom', 'hare-styles'));
  const dialog = page.locator('#hangout-dialog');
  await expect(dialog).toBeVisible();
  const hareCard = dialog.locator('[data-musician="hare-styles"]');
  await expect(hareCard).toBeVisible();
  const reqPills = hareCard.locator('.hangout-req-pill');
  const pillCount = await reqPills.count();
  expect(pillCount).toBeGreaterThan(0);
  for (let i = 0; i < pillCount; i++) {
    const text = (await reqPills.nth(i).textContent()) ?? '';
    expect(text).not.toMatch(/\d/);
  }
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();

  // Clicking an approaching musician (Elvis Parsley) opens their card with instrument picker + Recruit button.
  await talkTo(page, hotspotNamed('greenroom', 'elvis-parsley'));
  await expect(dialog).toBeVisible();
  const elvisCard = dialog.locator('[data-musician="elvis-parsley"]');
  await expect(elvisCard).toBeVisible();
  await expect(elvisCard).toHaveClass(/hangout-card-approaching/);

  await elvisCard.locator('[data-instrument="rhythm-guitar"]').click();
  await elvisCard.locator('.hangout-recruit').click();

  // Card closes, Elvis celebrates and leaves the park!
  await expect(dialog).toBeHidden();
  await expect(page.locator('[data-hotspot="elvis-parsley"]')).toHaveCount(0);
});
