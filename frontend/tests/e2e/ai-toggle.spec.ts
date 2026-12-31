import { expect, test } from './fixtures';
import { asPattern, content, conversation, enterPub, startOutsidePub, talkTo, triggerAsk } from './play';
import chats from '../../src/content/chats.json' with { type: 'json' };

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
  const written = (chats as { chats: Record<string, { opening: string; topics: { ask: string; reply: string }[] }[]> }).chats.bartender ?? [];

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
  await expect(panel.getByRole('button', { name: /See you around\./ })).toBeVisible();
  await expect(panel.locator('.dialogue-line')).toBeHidden();

  const asksForWork = asPattern(triggerAsk('bartender', 'offered-job'));
  const asks = written.flatMap((stage) => stage.topics).filter((t) => !asksForWork.test(t.ask));
  const texts = (await panel.locator('.dialogue-options button').allTextContents()).map((t) => t.replace(/^\d+\.?\s*/, '').trim());
  const at = texts.findIndex((text) => asks.some((t) => text.endsWith(t.ask)));
  expect(at, texts.join(' | ')).toBeGreaterThanOrEqual(0);
  const first = panel.locator('.dialogue-options button').nth(at);
  const topic = asks.find((t) => texts[at]!.endsWith(t.ask));
  await first.click();
  await expect(panel).toContainText(topic!.reply);

  const work = panel.getByRole('button', { name: asksForWork });
  await work.click();
  await expect(panel.locator('.dialogue-options button').first()).toBeVisible();
  await expect(panel).not.toContainText('The conversation is over.');
  expect(serverCalls).toBe(0);
});
