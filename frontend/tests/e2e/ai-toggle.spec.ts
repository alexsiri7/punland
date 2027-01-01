import { expect, test } from './fixtures';
import { content, conversation, enterPub, pickNext, startOutsidePub, talkTo } from './play';

// All character chats run deterministically from written conversation trees/chats:
// Settings no longer offers a Character AI toggle, and talking never calls /dialogue/turn.

test.use({ actionTimeout: 8_000 });

test('Settings has no Character AI toggle and chats run deterministically without AI', async ({ page }) => {
  test.slow();
  let serverCalls = 0;
  await page.route('**/dialogue/turn', async (route) => {
    serverCalls += 1;
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ line: 'AI line.', options: [], ended: false }) });
  });

  await startOutsidePub(page);
  await enterPub(page);
  await page.getByRole('button', { name: 'Settings' }).click();
  const settings = page.getByRole('region', { name: 'Settings' });
  await expect(settings).toBeVisible();
  await expect(settings.locator('.character-ai')).toHaveCount(0);
  await page.keyboard.press('Escape');

  await talkTo(page, content.bartender);
  const panel = conversation(page);
  await expect(panel).toBeVisible({ timeout: 30_000 });
  // Offline mode plays the character's conversation tree with numbered choices and a Leave option (no AI calls).
  await expect(panel.locator('.dialogue-options button').first()).toBeVisible({ timeout: 15_000 });
  await expect(panel.getByRole('button', { name: /Leave/ })).toBeVisible();
  // A question that comes back to the list: the first one offered may end the chat, as the job offer does.
  await pickNext(page, 'bartender-offline', 'act1-three-crows');
  await expect(panel.locator('.dialogue-options button').first()).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: '/tmp/punland-offline-chat.png' });
  expect(serverCalls).toBe(0);
});
