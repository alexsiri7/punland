import { expect, test } from './fixtures';
import { asPattern, clickHotspot, content, conversation, enterPub, startOutsidePub, talkTo, triggerIn } from './play';
import chats from '../../src/content/chats.json' with { type: 'json' };

// Acceptance test for openspec/specs/dialogue/spec.md, "Character AI setting" (#702):
// Selecting a device model in the Settings menu routes turns through /dialogue/prompt -> device model ->
// /dialogue/evaluate (recording history), shows the model badge on the dialogue panel, and
// falls back to /dialogue/turn with the fallback reason when the device model fails to parse.

test.use({ actionTimeout: 8_000 });

test('Playing a turn with a selected device model, and falling back to the server', async ({ page }) => {
  test.slow();

  let promptCalls = 0;
  let evaluateCalls = 0;
  let serverCalls = 0;

  await page.route('**/dialogue/prompt', async (route) => {
    promptCalls += 1;
    const body = route.request().postDataJSON() as { reply?: string | null; use_store?: boolean };
    expect(body.use_store).toBe(true);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        messages: [
          { role: 'system', content: 'You are the bartender of The Three Crows.' },
          { role: 'user', content: body.reply ?? '(The cat walks up.)' },
        ],
        tools: [],
        offered: [],
        opening: body.reply === null,
        done: false,
      }),
    });
  });

  await page.route('**/dialogue/evaluate', async (route) => {
    evaluateCalls += 1;
    const body = route.request().postDataJSON() as {
      reply?: string | null;
      raw_text: string;
      record?: boolean;
    };
    expect(body.record).toBe(true);
    let parsed: { line?: string; options?: string[] } | null = null;
    try {
      parsed = JSON.parse(body.raw_text) as { line?: string; options?: string[] };
    } catch {
      parsed = null;
    }
    const ok = Boolean(parsed && typeof parsed.line === 'string' && Array.isArray(parsed.options) && parsed.options.length >= 3);
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        parsed: ok,
        outcome: ok
          ? {
              line: parsed!.line,
              options: parsed!.options!.slice(0, 3).map((text) => ({ text })),
              ended: false,
              debug: { brief: 'You are the bartender.', offered: [], settled: [], done: false, by_model: true },
            }
          : {
              line: 'Canned fallback.',
              options: [],
              ended: true,
              reason: 'unavailable',
            },
        fired: [],
        rejected_tool_calls: [],
        offered: [],
        opening: body.reply === null,
        history: [],
      }),
    });
  });

  await page.route('**/dialogue/turn', async (route) => {
    serverCalls += 1;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        line: 'Server stepped in cleanly.',
        options: [{ text: 'Fair enough.' }, { text: 'Nice pub.' }, { text: 'See you around.' }],
        ended: false,
        debug: { brief: 'You are the bartender.', offered: [], settled: [], done: false, by_model: true },
      }),
    });
  });

  // Expose a stubbed Chrome Built-in AI (`LanguageModel`) that succeeds on the first two turns
  // (opening + first reply) and emits unparseable text on the third turn to trigger server fallback.
  await page.addInitScript(() => {
    let calls = 0;
    (window as unknown as { LanguageModel?: unknown }).LanguageModel = {
      async availability() {
        return 'available';
      },
      async create() {
        return {
          inputQuota: 4096,
          async prompt(userText: string) {
            calls += 1;
            if (calls === 1) {
              return JSON.stringify({
                line: '',
                options: ['Tell me about the pub.', 'Got any milk?', 'Just passing through.'],
              });
            }
            if (calls === 2) {
              return JSON.stringify({
                line: `Browser Nano heard: ${userText}`,
                options: ['Trigger fallback now.', 'Nice place.', 'Cheers.'],
              });
            }
            return 'Not valid JSON at all!';
          },
          destroy() {},
        };
      },
    };
  });

  await startOutsidePub(page);
  await enterPub(page);

  // Open the Settings menu and switch Character AI to Browser.
  const settingsButton = page.getByRole('button', { name: 'Settings' });
  await settingsButton.click();
  const aiSection = page.getByRole('region', { name: 'Settings' }).locator('.character-ai');
  await expect(aiSection).toBeVisible();
  await expect(aiSection.locator('input[value="server"]')).toBeChecked();
  await expect(aiSection.locator('input[value="android"]')).toBeDisabled();
  await expect(aiSection).toContainText('Android app only');

  const chromeRadio = aiSection.locator('input[value="chrome"]');
  await expect(chromeRadio).toBeEnabled();
  await chromeRadio.check();
  await expect(chromeRadio).toBeChecked();
  await page.screenshot({ path: '/tmp/punland-settings.png' });
  // The menu closed again (the choice stays).
  await page.keyboard.press('Escape');
  await expect(aiSection).toBeHidden();

  // Talk to the bartender: opening turn uses Browser AI.
  await clickHotspot(page, content.bartender);
  const panel = conversation(page);
  await expect(panel).toBeVisible();
  const badge = panel.locator('.dialogue-source');
  await expect(badge).toBeVisible();
  await expect(badge).toHaveText('Browser');
  expect(promptCalls).toBe(1);
  expect(evaluateCalls).toBe(1);
  expect(serverCalls).toBe(0);

  // Pick option 1: second turn also answered by Browser AI.
  await panel.getByRole('button', { name: 'Tell me about the pub.' }).click();
  await expect(panel).toContainText('Browser Nano heard: Tell me about the pub.');
  await expect(badge).toHaveText('Browser');
  expect(serverCalls).toBe(0);

  // Pick option 1 again: third turn emits unparseable output -> falls back to Server with badge.
  await panel.getByRole('button', { name: 'Trigger fallback now.' }).click();
  await expect(panel).toContainText('Server stepped in cleanly.');
  await expect(badge).toHaveClass(/fallback/);
  await expect(badge).toContainText('Server (fallback: Browser: output did not parse: No JSON object found');
  expect(serverCalls).toBe(1);
});

// openspec/specs/dialogue/spec.md, "Character AI setting": Talking offline with written chats.
test('Talking offline with written chats', async ({ page }) => {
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
  const aiSection = page.getByRole('region', { name: 'Settings' }).locator('.character-ai');
  await expect(aiSection).toContainText('AI chat');
  const offline = aiSection.locator('input[value="offline"]');
  await offline.check();
  await expect(offline).toBeChecked();
  await page.keyboard.press('Escape');

  // Through the hotspot's button: in the pub's opening view the middle of the bartender's button can
  // be the counter in front, and a click there only walks the cat over.
  await talkTo(page, content.bartender);
  const panel = conversation(page);
  // The cat walks to the bar first, seconds on CI's software rendering.
  await expect(panel).toBeVisible({ timeout: 30_000 });
  // The cat speaks first: nothing from the character until one of the chat's questions is picked
  // (no AI asked).
  await expect(panel.getByRole('button', { name: /See you around\./ })).toBeVisible();
  await expect(panel.locator('.dialogue-line')).toBeHidden();

  // A question picked is answered by its written reply, and isn't offered again.
  // Not the one about work, which is asked below: a chat fixed in dev mode can hold it as a topic too.
  const asksForWork = asPattern(triggerIn('bartender', 'offered-job').ask);
  const asks = written.flatMap((stage) => stage.topics).filter((t) => !asksForWork.test(t.ask));
  const texts = (await panel.locator('.dialogue-options button').allTextContents()).map((t) => t.replace(/^\d+\.?\s*/, '').trim());
  const at = texts.findIndex((text) => asks.some((t) => text.endsWith(t.ask)));
  expect(at, texts.join(' | ')).toBeGreaterThanOrEqual(0);
  const first = panel.locator('.dialogue-options button').nth(at);
  const topic = asks.find((t) => texts[at]!.endsWith(t.ask));
  await first.click();
  await expect(panel).toContainText(topic!.reply);

  // What sets a trigger off (here, asking for work) is asked among the replies, and the talk goes on.
  const work = panel.getByRole('button', { name: asksForWork });
  await work.click();
  await expect(panel.locator('.dialogue-options button').first()).toBeVisible();
  await expect(panel).not.toContainText('The conversation is over.');
  await page.screenshot({ path: '/tmp/punland-offline-chat.png' });
  expect(serverCalls).toBe(0);
});
