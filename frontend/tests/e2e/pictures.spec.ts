import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { clickHotspot, content, continueGame, game, seedSave } from './play';

// The picture view (presentation/ui/picture.ts): looking at The Three Crows' Wall of Fame zooms in
// on its band pictures, panning slowly across each while its line is the caption. A click,
// Escape or Leave goes back, and while it is open nothing else in the room takes a click.

const STATS = { followers: 0, musicians: 0, practice: 0, instruments: 1 };
const view = (page: Page) => page.locator('.picture-view');

async function lookAtTheWall(page: Page): Promise<void> {
  await seedSave(page, { room: 'pub', act: '1', goals: [], stats: STATS });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  await clickHotspot(page, content.wallOfFame);
  await expect(view(page)).toBeVisible({ timeout: 15_000 });
}

test('Looking at the Wall of Fame opens its pictures, and Escape closes them', async ({ page }) => {
  const pictures: string[] = [];
  page.on('response', (res) => {
    if (res.url().includes('/pictures/') && res.ok()) pictures.push(new URL(res.url()).pathname);
  });
  await lookAtTheWall(page);
  await expect(game(page)).toHaveAttribute('data-picture', /^pictures\/pub\/fame-.+\.webp$/);
  const caption = view(page).locator('.picture-caption');
  await expect(caption).toHaveText(/wall of fame/i);
  await expect(view(page).locator('img').last()).toHaveJSProperty('complete', true);
  expect(await view(page).locator('img').last().evaluate((img: HTMLImageElement) => img.naturalWidth)).toBe(2048);
  await expect(view(page)).toHaveAccessibleName(/wall of fame/i);
  await page.screenshot({ path: test.info().outputPath('wall-of-fame-zoomed.png') });

  // "." moves on to the next line, and with it the next picture.
  const first = await game(page).getAttribute('data-picture');
  await page.keyboard.press('.');
  await expect(game(page)).not.toHaveAttribute('data-picture', first ?? '');
  // All of them are fetched once the view opens, so each is ready when its line comes.
  await expect.poll(() => pictures.length).toBeGreaterThanOrEqual(4);

  // The picture pans: a moment later the same picture is drawn somewhere else.
  const sample = () =>
    page.evaluate(() => {
      const img = document.querySelector<HTMLImageElement>('.picture-view img:last-of-type');
      return { picture: document.querySelector<HTMLElement>('#game')?.dataset.picture, transform: img ? getComputedStyle(img).transform : '' };
    });
  await expect
    .poll(async () => {
      const before = await sample();
      await page.waitForTimeout(400);
      const after = await sample();
      return after.picture === before.picture && after.transform !== before.transform;
    })
    .toBe(true);
  await page.screenshot({ path: test.info().outputPath('wall-of-fame-mid-pan.png') });

  await page.keyboard.press('Escape');
  await expect(view(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-picture', '');
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
});

test('While the pictures are open, clicks on the room are ignored, and a click goes back', async ({ page }) => {
  await lookAtTheWall(page);
  const at = await game(page).getAttribute('data-player');
  // The bartender's spot, under the view: the click closes the view and nothing else.
  const bartender = await page.evaluate(() => {
    const button = document.querySelector<HTMLElement>(
      '[aria-label="Hotspots"] button[aria-label="Bartender"], [aria-label="Hotspots"] button[aria-label="Nina"]',
    );
    const box = button?.getBoundingClientRect();
    return box ? { x: box.x + box.width / 2, y: box.y + box.height / 2 } : null;
  });
  expect(bartender).not.toBeNull();
  // The room's buttons and the inventory can't be reached while it is open.
  await expect(page.getByRole('group', { name: 'Hotspots' })).toHaveAttribute('inert', '');
  // In the bigger pub her spot can lie beside the view: the click goes in the view, as near it as it can.
  const box = (await view(page).boundingBox())!;
  const clamp = (v: number, lo: number, size: number) => Math.min(Math.max(v, lo + 10), lo + size - 10);
  await page.mouse.click(clamp(bartender!.x, box.x, box.width), clamp(bartender!.y, box.y, box.height));
  await expect(view(page)).toBeHidden();
  await page.waitForTimeout(1_000);
  expect(await game(page).getAttribute('data-player')).toBe(at);
  await expect(page.getByRole('dialog')).toHaveCount(0);

  // Leave goes back too.
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  await clickHotspot(page, content.wallOfFame);
  await expect(view(page)).toBeVisible({ timeout: 15_000 });
  await view(page).getByRole('button', { name: 'Leave' }).click();
  await expect(view(page)).toBeHidden();
  // And the room takes clicks again.
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  await expect(page.getByRole('group', { name: 'Hotspots' })).not.toHaveAttribute('inert', '');
});
