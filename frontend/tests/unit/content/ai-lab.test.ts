import { describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../../src/content';
import { buildLabFacts, buildLabPresets, labCharacters, mountAiLab } from '../../../src/app/aiLab';
import { AiLabApi } from '../../../src/services/aiLabApi';
import { type ToolDefinition } from '../../../src/services/aiProvider';
import { createAndroidProvider } from '../../../src/services/providerAndroid';
import { createChromeProvider } from '../../../src/services/providerChrome';
import { createServerProvider } from '../../../src/services/providerServer';
import { createWebGpuProvider } from '../../../src/services/providerWebGpu';

const FIRE_TOOL: ToolDefinition = {
  type: 'function',
  function: {
    name: 'fire_trigger',
    description: 'Set off a story trigger whose condition just happened.',
    parameters: {
      type: 'object',
      properties: {
        trigger: { type: 'string', enum: ['serve-milk', 'saw-mayors-hair'] },
        instrument: { type: 'string', enum: ['guitar', 'bass'] },
      },
      required: ['trigger'],
    },
  },
};

describe('AI Lab UI & orchestration', () => {
  it('loads built-in characters and presets, runs available models in parallel, and exports JSON', async () => {
    const content = loadContent();
    expect(labCharacters(content).map((c) => c.id)).toContain('bartender');
    const presets = buildLabPresets();
    expect(presets.length).toBeGreaterThanOrEqual(4);
    const facts = buildLabFacts(content, presets[1]!.buildState(content), 'bartender');
    expect(facts.carrying).toContain('broken-guitar');

    const fetchMock = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      const path = String(url);
      if (path.endsWith('/dialogue/turn')) {
        return new Response(
          JSON.stringify({
            line: 'Server milk poured.',
            options: [{ text: 'Thanks' }, { text: 'Nice pub' }, { text: 'Bye' }],
            ended: false,
            fired: ['serve-milk'],
            mood: 'smug',
          }),
          { status: 200 },
        );
      }
      if (path.endsWith('/dialogue/prompt')) {
        return new Response(
          JSON.stringify({
            messages: [
              { role: 'system', content: 'You are the bartender.' },
              { role: 'user', content: 'Milk please!' },
            ],
            tools: [FIRE_TOOL],
            offered: ['serve-milk'],
            opening: false,
            done: false,
          }),
          { status: 200 },
        );
      }
      if (path.endsWith('/dialogue/evaluate')) {
        const body = JSON.parse(String(init?.body)) as { raw_text: string; tool_calls: unknown[] };
        const ok = body.raw_text.includes('Chrome milk');
        return new Response(
          JSON.stringify({
            parsed: ok,
            outcome: {
              line: ok ? 'Chrome milk poured.' : 'Canned fallback.',
              options: ok ? [{ text: 'Cheers' }, { text: 'Cool' }, { text: 'Later' }] : [],
              ended: !ok,
              fired: ok && body.tool_calls.length > 0 ? ['serve-milk'] : undefined,
              reason: ok ? undefined : 'unavailable',
            },
            fired: ok && body.tool_calls.length > 0 ? ['serve-milk'] : [],
            rejected_tool_calls: [],
            offered: ['serve-milk'],
            opening: false,
            history: [
              { speaker: 'cat', text: 'Milk please!' },
              { speaker: 'character', text: ok ? 'Chrome milk poured.' : 'Canned fallback.' },
            ],
          }),
          { status: 200 },
        );
      }
      return new Response('not found', { status: 404 });
    });

    const api = new AiLabApi({
      base: 'https://api.test',
      headers: () => ({ Authorization: 'Bearer dev' }),
      fetch: fetchMock,
    });

    const chrome = createChromeProvider({
      getApi: () => ({
        availability: async () => 'available',
        create: async () => ({
          inputQuota: 4096,
          prompt: async () =>
            JSON.stringify({
              line: 'Chrome milk poured.',
              options: ['Cheers', 'Cool', 'Later'],
              tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
            }),
        }),
      }),
    });

    let copied = '';
    const host = document.createElement('div');
    document.body.replaceChildren(host);
    const lab = mountAiLab(host, content, {
      api,
      providers: [
        createServerProvider(),
        chrome,
        createWebGpuProvider({ hasWebGpu: () => false }),
        createAndroidProvider({ getCapacitor: () => undefined }),
      ],
      copyText: async (text) => {
        copied = text;
      },
    });
    await lab.ready;

    expect(host.querySelector('[data-provider="android"]')?.textContent).toContain('app only');
    expect(host.querySelector('[data-provider="webgpu"]')?.textContent).toContain('not available (no WebGPU)');

    const textarea = host.querySelector<HTMLTextAreaElement>('.ai-lab-input')!;
    textarea.value = 'Milk please!';
    host.querySelector<HTMLButtonElement>('.ai-lab-btn-primary')!.click();

    await vi.waitFor(() => {
      expect(host.querySelector('[data-provider="server"]')?.textContent).toContain('Server milk poured.');
      expect(host.querySelector('[data-provider="chrome"]')?.textContent).toContain('Chrome milk poured.');
    });

    expect(host.querySelector('[data-provider="chrome"]')?.textContent).toContain('fired: serve-milk');
    expect(host.querySelector('[data-provider="chrome"]')?.textContent).toContain('Prompt:');

    // Copy results as JSON button
    const copyBtn = [...host.querySelectorAll('button')].find((b) => b.textContent?.includes('Copy results as JSON'))!;
    copyBtn.click();
    await vi.waitFor(() => expect(copied).toContain('Chrome milk poured.'));
    const exported = JSON.parse(copied) as { character: string; columns: Array<{ id: string; turns: unknown[] }> };
    expect(exported.character).toBe('bartender');
    expect(exported.columns.find((c) => c.id === 'chrome')?.turns).toHaveLength(1);

    lab.destroy();
  });
});
