import { expect, test } from './fixtures';

// E2E test for the dev-only AI Lab page (`/?ai-lab`, issue #701).
// Local builds have `__DRAFTS__ = true`, just like `dev.spec.ts`.

test('AI Lab compares available models side by side across turns and copies JSON', async ({ page }) => {
  // Stub the backend dialogue turn, prompt, and evaluate routes.
  await page.route('**/dialogue/turn', async (route) => {
    const body = route.request().postDataJSON() as { reply?: string | null };
    const line = body.reply?.includes('milk')
      ? 'One chilled milk, on the house, kid.'
      : 'Slow night at The Three Crows. What brings a literal cat in here?';
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        line,
        options: [
          { text: 'Can I get a glass of milk?' },
          { text: 'Tell me about the crows.' },
          { text: 'Just looking around.' },
        ],
        ended: false,
        fired: body.reply?.includes('milk') ? ['serve-milk'] : undefined,
        mood: 'smug',
        gesture: 'nod',
      }),
    });
  });

  await page.route('**/dialogue/prompt', async (route) => {
    const body = route.request().postDataJSON() as {
      reply?: string | null;
      history?: Array<{ speaker: string; text: string }>;
    };
    const messages = [
      { role: 'system', content: 'You are the bartender of The Three Crows in Punland.' },
      ...(body.history ?? []).map((h) => ({
        role: h.speaker === 'character' ? 'assistant' : 'user',
        content: h.text,
      })),
      { role: 'user', content: body.reply ?? '(The cat walks up to you.)' },
    ];
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        messages,
        tools: [
          {
            type: 'function',
            function: {
              name: 'fire_trigger',
              description: 'Set off a story trigger whose condition just happened.',
              parameters: {
                type: 'object',
                properties: { trigger: { type: 'string', enum: ['serve-milk'] } },
                required: ['trigger'],
              },
            },
          },
        ],
        offered: ['serve-milk'],
        opening: body.reply === null,
        done: false,
      }),
    });
  });

  await page.route('**/dialogue/evaluate', async (route) => {
    const body = route.request().postDataJSON() as {
      reply?: string | null;
      raw_text: string;
      tool_calls?: Array<{ name: string; arguments?: { trigger?: string } }>;
      history?: Array<{ speaker: string; text: string }>;
    };
    let parsedJson: { line?: string; options?: string[]; mood?: string } | null = null;
    try {
      parsedJson = JSON.parse(body.raw_text);
    } catch {
      parsedJson = null;
    }
    const ok = Boolean(parsedJson && typeof parsedJson.line === 'string' && Array.isArray(parsedJson.options));
    const fired = (body.tool_calls ?? [])
      .map((c) => c.arguments?.trigger)
      .filter((t): t is string => t === 'serve-milk');
    const line = ok ? parsedJson!.line! : 'Busy night, kid. Come back later.';
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        parsed: ok,
        outcome: {
          line,
          options: ok ? parsedJson!.options!.map((text) => ({ text })) : [],
          ended: !ok,
          fired: fired.length > 0 ? fired : undefined,
          mood: ok ? parsedJson?.mood : undefined,
          reason: ok ? undefined : 'unavailable',
        },
        fired,
        rejected_tool_calls: [],
        offered: ['serve-milk'],
        opening: body.reply === null,
        history: [
          ...(body.history ?? []),
          ...(body.reply ? [{ speaker: 'cat', text: body.reply }] : []),
          { speaker: 'character', text: line },
        ],
      }),
    });
  });

  // Provide a mock Chrome Prompt API (LanguageModel) so we see both Server and Chrome columns answer live.
  await page.addInitScript(() => {
    let callCount = 0;
    (window as unknown as { LanguageModel: unknown }).LanguageModel = {
      availability: async () => 'available',
      create: async () => ({
        inputQuota: 4096,
        inputUsage: 180,
        measureInputUsage: async () => 24,
        async *promptStreaming(input: string) {
          callCount += 1;
          if (callCount === 1) {
            yield JSON.stringify({
              line: 'Pouring you a cold glass of milk right now, purr-fectly chilled!',
              options: ['Thanks!', 'Who are the crows?', 'Nice pub.'],
              mood: 'curious',
              tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
            });
          } else {
            // Second turn intentionally returns non-JSON to verify parse-failure reporting.
            yield `Sure thing! Replying to: ${input}`;
          }
        },
        destroy() {},
      }),
    };
  });

  await page.goto('/?ai-lab');
  await expect(page).toHaveTitle('AI Lab — Tune Story');
  await expect(page.getByRole('heading', { name: 'AI Lab' })).toBeVisible();

  const serverCol = page.locator('[data-provider="server"]');
  const chromeCol = page.locator('[data-provider="chrome"]');
  const webgpuCol = page.locator('[data-provider="webgpu"]');
  const androidCol = page.locator('[data-provider="android"]');

  await expect(serverCol).toContainText('ready');
  await expect(chromeCol).toContainText('ready');
  await expect(androidCol).toContainText('app only');
  await expect(webgpuCol).toBeVisible();

  // Turn 1: send a line that triggers serve-milk.
  await page.getByLabel('Player line').fill('Could I get a glass of milk please?');
  await page.getByRole('button', { name: 'Send to all' }).click();

  await expect(serverCol).toContainText('One chilled milk, on the house, kid.');
  await expect(serverCol).toContainText('fired: serve-milk');
  await expect(chromeCol).toContainText('Pouring you a cold glass of milk right now');
  await expect(chromeCol).toContainText('fired: serve-milk');
  await expect(chromeCol).toContainText('4,096');

  // Turn 2: verify multi-turn and JSON parse-failure reporting in the Chrome column.
  await page.getByLabel('Player line').fill('Tell me about Sheryl Caw.');
  await page.getByRole('button', { name: 'Send to all' }).click();

  await expect(serverCol).toContainText('Turn 2');
  await expect(chromeCol).toContainText('Turn 2');
  await expect(chromeCol).toContainText('JSON did not parse');

  // Visual inspection screenshot as required by CLAUDE.md for UI changes.
  await page.screenshot({ path: '/tmp/punland-ai-lab.png', fullPage: true });
});
