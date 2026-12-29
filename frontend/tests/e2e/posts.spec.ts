import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  clickHotspot,
  continueGame,
  game,
  having,
  hotspotIn,
  hotspotNamed,
  linesOf,
  seedSave,
  skipLines,
  talkTo,
} from './play';

// Acceptance test for openspec/specs/worlds/spec.md, "Checking things online": what the player
// looks at in the online world comes up as a post, a photo of it with the line as its caption; and
// "A message is in its post": a message read online is written in the picture.

const post = (page: Page) => page.getByRole('figure');

/** Requirement: A group in a post. The message covers none of the photo. */
async function expectClearOfMessage(page: Page) {
  // Laid out in the frame, before the post's tilt.
  const { foot, top } = await post(page).evaluate((figure) => {
    const img = figure.querySelector('img')!;
    return { foot: img.offsetTop + img.offsetHeight, top: figure.querySelector<HTMLElement>('.post-message')!.offsetTop };
  });
  expect(foot).toBeGreaterThan(0);
  expect(top).toBeGreaterThanOrEqual(foot);
}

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
  const hashtag = hotspotNamed('timeline', 'hashtag');
  await talkTo(page, hashtag);
  await expect(post(page)).toBeVisible({ timeout: 15_000 });
  await expect(post(page)).toHaveAccessibleName(hashtag);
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

  await clickHotspot(page, hotspotNamed('timeline', 'suggested'));
  await expect(post(page)).toBeVisible({ timeout: 15_000 });
  // The ad's own text is written in the picture, on one group photo of Starchy & Husk's portraits,
  // not the renderer's photo of the signpost and the floor round it, and no title card over the view.
  const detectivesAd = linesOf(having(hotspotIn('timeline', 'suggested').interactions, { act: '3' }))[0]!;
  await expect(post(page).locator('.post-message')).toHaveText(detectivesAd);
  await expect(post(page).locator('figcaption')).toBeHidden();
  await expect(page.locator('.caption')).toBeHidden();
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-portrait/, { timeout: 15_000 });
  await expect(photo).toHaveAttribute('src', /^data:image\/png/);
  await expectClearOfMessage(page);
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

  await clickHotspot(page, hotspotNamed('inbox', 'pigeonholes'));
  // The player's line about it is his own, over his head; then the bartender's message comes up,
  // written in the picture, and nobody says it.
  const bartenderMsg = linesOf(having(hotspotIn('inbox', 'pigeonholes').interactions, { act: '3' }))[1]!;
  await expect(post(page)).toBeVisible({ timeout: 30_000 });
  await expect(post(page).locator('.post-message')).toHaveText(bartenderMsg);
  await expect(page.locator('.speech')).not.toContainText(bartenderMsg);
  // The bartender's portrait, not the renderer's photo of the pigeonholes.
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-portrait/, { timeout: 15_000 });
  await page.screenshot({ path: test.info().outputPath('post-bartender.png') });
});

async function groupChat(page: Page) {
  // Requirement: A group in a post.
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

  await talkTo(page, hotspotNamed('inbox', 'unread'));
  const quitMsg = linesOf(having(hotspotIn('inbox', 'unread').interactions, { flag: 'band-quit-msgs' }))[1]!;
  await expect(post(page).locator('.post-message')).toHaveText(quitMsg, { timeout: 30_000 });
  // One photo of the three of them, not Bark Anthony's portrait alone.
  const photo = post(page).locator('img');
  await expect(photo).toHaveClass(/post-group/, { timeout: 15_000 });
  await expectClearOfMessage(page);
  await page.screenshot({ path: test.info().outputPath('post-group-chat.png') });
}

test("The band's group chat shows the members who left", ({ page }) => groupChat(page));

test.describe('on a phone held sideways', () => {
  test.use({ viewport: { width: 740, height: 360 }, hasTouch: true, isMobile: true });

  test("The band's group chat shows the members who left", async ({ page }) => {
    await groupChat(page);
    // The phone's own layout of the post (style.css, .ui.phone).
    await expect(page.locator('.ui.phone')).toBeAttached();
  });
});
