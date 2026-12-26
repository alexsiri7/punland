import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, seedSave, skipLines, talkTo } from './play';

// Acceptance test for openspec/specs/worlds/spec.md, "Checking things online": what the player
// looks at in the online world comes up as a post, a photo of it with the line as its caption; and
// "A message is in its post": a message read online is written in the picture.

const post = (page: Page) => page.getByRole('figure');

test('Checking something online shows a photo with a caption', async ({ page }) => {
  // Requirement: Checking things online.
  test.slow();
  await seedSave(page, {
    room: 'timeline',
    act: '2',
    goals: [],
    flags: { 'page-made': true, 'online-open': true },
    stats: { followers: 12, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'timeline');
  await skipLines(page);

  // Requirement: How a post's subject is drawn (something flat on the floor, from above).
  // The hashtag on the floor names nobody: its post is the renderer's photo of it.
  // The belt carries it past, so a pointer aimed at it can miss, or find it gone round the back: it is
  // chosen by its button, as from the keyboard.
  await talkTo(page, 'Hashtag');
  await expect(post(page)).toBeVisible({ timeout: 15_000 });
  await expect(post(page)).toHaveAccessibleName('Hashtag');
  // Captioned with the line said about it.
  await expect(post(page).locator('figcaption')).toHaveText(/\S/);
  // The photo is the renderer's, drawn as it came up.
  const photo = post(page).locator('img');
  await expect(photo).toHaveAttribute('src', /^data:image\/jpeg/);
  expect(await photo.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(100);
  // Not said over the player's head as well.
  await expect(page.locator('.speech')).toBeHidden();
  await page.screenshot({ path: test.info().outputPath('post-hashtag.png') });

  // Skipping the line takes the post away with it.
  await page.keyboard.press('.');
  await expect(post(page)).toBeHidden();
});

test('A post about two characters shows both', async ({ page }) => {
  // Requirement: A post's photo; and A message is in its post (An ad's text is written in its photo).
  test.slow();
  await seedSave(page, {
    room: 'timeline',
    act: '3',
    goals: ['find-out'],
    flags: { 'page-made': true, 'online-open': true, 'clue-online-lines': true },
    stats: { followers: 12, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'timeline');
  await skipLines(page);

  await clickHotspot(page, 'Suggested for you');
  await expect(post(page)).toBeVisible({ timeout: 15_000 });
  // The ad's own text is written in the picture, on one group photo of Starchy & Husk's portraits,
  // not the renderer's photo of the signpost and the floor round it, and no title card over the view.
  await expect(post(page).locator('.post-message')).toHaveText(/STARCHY & HUSK, PRIVATE DETECTIVES/);
  await expect(post(page).locator('figcaption')).toBeHidden();
  await expect(page.locator('.caption')).toBeHidden();
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-portrait/, { timeout: 15_000 });
  await expect(photo).toHaveAttribute('src', /^data:image\/png/);
  await page.screenshot({ path: test.info().outputPath('post-detectives.png') });
});

test('A message someone sent is in the picture, not said aloud', async ({ page }) => {
  // Requirement: A post's photo; and A message is in its post.
  test.slow();
  await seedSave(page, {
    room: 'inbox',
    act: '3',
    goals: [],
    flags: { 'page-made': true, 'online-open': true },
    stats: { followers: 12, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'inbox');
  await skipLines(page);

  await clickHotspot(page, 'Pigeonholes');
  // The player's line about it is his own, over his head; then the bartender's message comes up,
  // written in the picture, and nobody says it.
  await expect(post(page)).toBeVisible({ timeout: 30_000 });
  await expect(post(page).locator('.post-message')).toHaveText(/Your milk's waiting/);
  await expect(page.locator('.speech')).not.toContainText(/Your milk's waiting/);
  // The bartender's portrait, not the renderer's photo of the pigeonholes.
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-portrait/, { timeout: 15_000 });
  await page.screenshot({ path: test.info().outputPath('post-bartender.png') });
});

test("The band's group chat shows the members who left", async ({ page }) => {
  // Requirement: A post's photo; and How a post's subject is drawn (a group stands clear of the message).
  test.slow();
  await seedSave(page, {
    room: 'inbox',
    act: '3',
    goals: [],
    flags: {
      'page-made': true,
      'online-open': true,
      'lv-days': true,
      'band-quit-msgs': true,
      'bark-took-bob-marrow': true,
      'bark-took-jimi-hendricks': true,
      'bark-took-frank-sinatrout': true,
    },
    stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'inbox');
  await skipLines(page);

  await talkTo(page, 'Unread');
  await expect(post(page).locator('.post-message')).toHaveText(/Can't be in a band with a wanted cat/, { timeout: 30_000 });
  // One photo of the three of them, not Bark Anthony's portrait alone.
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-group/, { timeout: 15_000 });
  // They stand above the message, which covers none of it.
  const [padding, message] = await Promise.all([
    photo.evaluate((img) => parseFloat(getComputedStyle(img).paddingBottom)),
    post(page).locator('.post-message').evaluate((p: HTMLElement) => p.offsetHeight),
  ]);
  expect(padding).toBeGreaterThanOrEqual(message - 1);
  await page.screenshot({ path: test.info().outputPath('post-group-chat.png') });
});
