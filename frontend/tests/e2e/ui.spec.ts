import { expect, test } from './fixtures';
import { arrive, clickScene, content, game, hotspot } from './play';

// Regression tests for the DOM UI (presentation/ui, docs/ARCHITECTURE.md section 5). These are
// not acceptance tests: they cover paths that cross the renderer, the app and the UI.

test.use({ actionTimeout: 5_000 });

test('A floor click clears the name of a hotspot that has keyboard focus', async ({ page }) => {
  // The canvas keeps focus on the tabbed button through a floor click, so its blur never fires:
  // the walk itself (app/game.ts -> ui.walked) has to clear the name.
  await arrive(page);
  await hotspot(page, content.board).focus();
  await expect(game(page)).toHaveAttribute('data-hover', content.board);
  await clickScene(page, content.pavement);
  await expect(game(page)).toHaveAttribute('data-hover', '');
});

test('Without WebGL, the 3D renderer says so on #game', async ({ page }) => {
  await page.addInitScript(() => {
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, id: string, options?: unknown) {
      return id.startsWith('webgl') ? null : getContext.call(this, id, options);
    } as typeof getContext;
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page).getByRole('alert')).toContainText('WebGL');
});

test('On a computer, the game goes full screen only from its button', async ({ page }) => {
  // Scenes spec, "Full screen": a mouse click on Continue leaves the page as it is, and
  // the full-screen button at the scene's top right puts it full screen and takes it out.
  await arrive(page);
  await expect.poll(() => page.evaluate(() => document.fullscreenElement)).toBeNull();
  const size = page.viewportSize();
  expect(await game(page).boundingBox()).toEqual({ x: 0, y: 0, width: size?.width, height: size?.height });
  const button = page.getByRole('button', { name: 'Full screen', exact: true });
  await expect(button).toBeVisible();
  const box = await button.boundingBox();
  const canvas = await page.locator('#game canvas').boundingBox();
  if (!box || !canvas) throw new Error('no button or canvas');
  expect(box.x + box.width).toBeLessThanOrEqual(canvas.x + canvas.width);
  expect(box.y).toBeLessThan(canvas.y + canvas.height / 4);
  await button.click();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement !== null)).toBe(true);
  await page.getByRole('button', { name: 'Leave full screen' }).click();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement)).toBeNull();
});
