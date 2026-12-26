import { expect, test } from './fixtures';
import { content, continueGame, game, seedSave } from './play';

// Acceptance tests for the Online Musicians' Hangout ("Greenroom").

test.use({ actionTimeout: 10_000 });

test('Musicians Hangout opens in Online World, shows qualitative requirements, and recruits approaching musicians', async ({
  page,
}) => {
  await seedSave(page, {
    room: 'feed',
    act: '2',
    goals: ['make-page'],
    bandName: 'The Whiskers',
    stats: { ...content.newStats, 'music-quality': 420 },
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'feed');
  await expect(game(page)).toHaveAttribute('data-world', 'online');

  const greenroomBtn = page.locator('.hangout-toggle');
  await expect(greenroomBtn).toBeVisible();
  await expect(greenroomBtn).toHaveAttribute('data-approaching', '');

  await greenroomBtn.click();
  const dialog = page.getByRole('dialog', { name: "Musicians' Hangout" });
  await expect(dialog).toBeVisible();

  // Approaching musicians spotlighted at the top
  const elvisCard = dialog.locator('[data-musician="elvis-parsley"]');
  await expect(elvisCard).toBeVisible();
  await expect(elvisCard).toHaveClass(/hangout-card-approaching/);

  // Non-approaching musicians show qualitative requirement pills with ZERO digits
  const reqPills = dialog.locator('.hangout-req-pill');
  const pillCount = await reqPills.count();
  expect(pillCount).toBeGreaterThan(0);
  for (let i = 0; i < pillCount; i++) {
    const text = (await reqPills.nth(i).textContent()) ?? '';
    expect(text).not.toMatch(/\d/);
  }

  // Pick Rhythm guitar for Elvis and recruit him cleanly
  await elvisCard.locator('[data-instrument="rhythm-guitar"]').click();
  await elvisCard.locator('.hangout-recruit').click();

  // Elvis leaves the hangout and his celebratory line appears
  await expect(dialog.locator('[data-musician="elvis-parsley"]')).toHaveCount(0);
  const celebration = dialog.locator('.hangout-celebration');
  await expect(celebration).toBeVisible();
  await expect(celebration).toContainText('Elvis Parsley');
  await expect(celebration).toContainText('Rhythm guitar');

  // Escape closes the hangout cleanly
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
});
