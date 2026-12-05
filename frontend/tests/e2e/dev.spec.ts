import { expect, test } from './fixtures';
import { arrive, clickHotspot, content, conversation, enterPub, inventoryItem, openInventory, startOutsidePub, stubDialogue } from './play';

// Acceptance tests for the scenes spec's "Dev mode": the e2e build is a local build, which has
// dev mode, as the dev site does.

test('Carrying anything', async ({ page }) => {
  // Requirement: Dev mode. With dev mode on, every item is listed with a checkbox, ticked while
  // carried; ticking one carries it, unticking puts it away.
  await arrive(page);
  const dev = page.getByRole('button', { name: /^Dev mode/ });
  await expect(dev).toHaveAttribute('aria-pressed', 'false');
  await dev.click();
  await expect(dev).toHaveAttribute('aria-pressed', 'true');
  const items = page.getByRole('region', { name: 'Dev: items' });
  const box = items.getByRole('checkbox', { name: 'Glass of milk' });
  await expect(box).not.toBeChecked();
  await box.check();
  await openInventory(page);
  await expect(inventoryItem(page, /glass of milk/i)).toBeVisible();
  await page.keyboard.press('Escape');
  await box.uncheck();
  await expect(inventoryItem(page, /glass of milk/i)).toHaveCount(0);
  // Remembered: on again after a reload.
  await page.reload();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('button', { name: /^Dev mode/ })).toHaveAttribute('aria-pressed', 'true');
});

test('Seeing a character\'s state', async ({ page }) => {
  // Requirement: Dev mode shows a character's state. While the player talks with a character, its brief, goal, attempts and
  // triggers, as the backend sends them on the dev site, are shown beside the conversation.
  test.slow();
  await stubDialogue(page, () => ({
    line: 'Another musician. Wipe your paws.',
    options: [{ text: 'Nice pub.', reaches_goal: false }],
    goal_reached: false,
    ended: false,
    debug: {
      brief: 'You are the bartender of The Three Crows.',
      goal_open: true,
      goal_reached: false,
      attempts: 1,
      reaching: 0,
      conceding: false,
      offered: ['lives-here'],
      settled: [],
      done: false,
      by_model: true,
    },
  }));
  await startOutsidePub(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  await enterPub(page);
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toBeVisible();
  const state = page.getByRole('region', { name: 'Dev: character state' });
  await expect(state).toContainText('You are the bartender of The Three Crows.');
  await expect(state).toContainText('lives-here');
  await page.screenshot({ path: 'test-results/dev-mode.png' });
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(state).toBeHidden();
});
