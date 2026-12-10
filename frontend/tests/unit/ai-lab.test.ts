import { describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../src/content';
import { buildLabFacts, buildLabPresets, labCharacters, mountAiLab } from '../../src/app/aiLab';
import { AiLabApi } from '../../src/services/aiLabApi';
import {
  ContextWindowExceededError,
  type ToolDefinition,
  augmentMessagesWithTools,
  estimateTokens,
  parseDeviceOutput,
  toolsToPromptInstructions,
} from '../../src/services/aiProvider';
import { createAndroidProvider, JSON_REMINDER } from '../../src/services/providerAndroid';
import { createChromeProvider } from '../../src/services/providerChrome';
import { createServerProvider } from '../../src/services/providerServer';
import { createWebGpuProvider, ENGINE_LOST_MESSAGE, engineLost, WEBGPU_GEMMA_MODELS } from '../../src/services/providerWebGpu';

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

describe('aiProvider helpers', () => {
  it('estimates prompt token counts approximately', () => {
    const tokens = estimateTokens([
      { role: 'system', content: 'You are a bartender in Punland.' },
      { role: 'user', content: 'Hello there!' },
    ]);
    expect(tokens).toBeGreaterThan(15);
    expect(tokens).toBeLessThan(60);
  });

  it('converts tool definitions into JSON-output instructions and augments system messages', () => {
    const text = toolsToPromptInstructions([FIRE_TOOL]);
    expect(text).toContain('fire_trigger');
    expect(text).toContain('"serve-milk"');
    expect(text).toContain('"saw-mayors-hair"');
    expect(text).toContain('"instrument"');
    expect(text).toContain('"tool_calls"');

    const augmented = augmentMessagesWithTools([{ role: 'system', content: 'Base brief.' }], [FIRE_TOOL]);
    expect(augmented[0]!.content).toContain('Base brief.');
    expect(augmented[0]!.content).toContain('On-device tool calling:');
    expect(toolsToPromptInstructions([])).toBe('');
  });

  it('parses device JSON output, unwraps code fences, extracts tool calls, and reports invalid JSON', () => {
    const fenced = [
      '```json',
      JSON.stringify({
        line: 'One milk coming up.',
        options: ['Thanks!', 'Nice pub.', 'Bye.'],
        tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
      }),
      '```',
    ].join('\n');
    const parsed = parseDeviceOutput(fenced, [FIRE_TOOL]);
    expect(parsed.jsonParsed).toBe(true);
    expect(parsed.parseError).toBeNull();
    expect(parsed.toolCalls).toEqual([{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }]);

    // Shorthand tool call field also works
    const shorthand = JSON.stringify({
      line: 'Here you go.',
      options: ['A', 'B', 'C'],
      fire_trigger: { trigger: 'serve-milk' },
    });
    expect(parseDeviceOutput(shorthand, [FIRE_TOOL]).toolCalls).toEqual([
      { name: 'fire_trigger', arguments: { trigger: 'serve-milk' } },
    ]);

    // Malformed JSON is reported clearly
    const bad = parseDeviceOutput('Sure! Here is my answer: {line: broken', [FIRE_TOOL]);
    expect(bad.jsonParsed).toBe(false);
    expect(bad.parseError).toBeTruthy();
    expect(bad.toolCalls).toEqual([]);
  });
});

describe('mending a small model\'s answer', () => {
  const answer = (raw: string) => {
    const parsed = parseDeviceOutput(raw, [FIRE_TOOL]);
    return parsed.jsonParsed ? (JSON.parse(parsed.textForEvaluate) as Record<string, unknown>) : null;
  };

  it('closes an answer cut off mid-string, and an unclosed code fence', () => {
    expect(answer('```json\n{"line": "Evening, love.", "options": ["Hi.", "Milk?", "Bye. (leave)"], "mood": "cur')).toEqual({
      line: 'Evening, love.',
      options: ['Hi.', 'Milk?', 'Bye. (leave)'],
      mood: 'cur',
    });
  });

  it('drops a key cut off before its value, and trailing commas', () => {
    expect(answer('Character: {"line": "Evening.", "options": ["A", "B", "C",], "gest')).toEqual({
      line: 'Evening.',
      options: ['A', 'B', 'C'],
    });
  });

  it('takes options as objects or as one string, and keys in any case', () => {
    expect(answer('{"Line": "Hi.", "Options": [{"text": "A"}, {"text": "B"}, {"text": "C"}]}')).toEqual({
      line: 'Hi.',
      options: ['A', 'B', 'C'],
    });
    expect(answer('{"reply": "Hi.", "options": "1. A\\n2. B\\n3. C"}')).toMatchObject({ line: 'Hi.', options: ['A', 'B', 'C'] });
  });
});

describe('model providers', () => {
  it('Chrome built-in AI reports unavailability, streams tokens, and checks inputQuota', async () => {
    const missing = createChromeProvider({ getApi: () => undefined });
    expect(await missing.checkAvailability()).toEqual({
      state: 'unavailable',
      label: 'not available (no Prompt API)',
    });

    const downloadable = createChromeProvider({
      getApi: () => ({
        availability: async () => 'downloadable',
        create: async () => ({ prompt: async () => '' }),
      }),
    });
    expect(await downloadable.checkAvailability()).toEqual({
      state: 'downloadable',
      label: 'not available (downloadable)',
    });

    let ticks = 0;
    const now = () => (ticks += 50);
    const destroyed = vi.fn();
    const ready = createChromeProvider({
      now,
      getApi: () => ({
        availability: async () => 'available',
        create: async () => ({
          inputQuota: 200,
          inputUsage: 40,
          measureInputUsage: async () => 20,
          prompt: async () => 'unused',
          async *promptStreaming() {
            yield '{"line": "Hi", ';
            yield '{"line": "Hi", "options": ["A", "B", "C"]}';
          },
          destroy: destroyed,
        }),
      }),
    });
    expect(await ready.checkAvailability()).toEqual({ state: 'available', label: 'ready' });
    const res = await ready.generate({
      messages: [
        { role: 'system', content: 'Brief' },
        { role: 'user', content: 'Hello' },
      ],
      tools: [],
      estimatedTokens: 30,
    });
    expect(res.rawText).toBe('{"line": "Hi", "options": ["A", "B", "C"]}');
    expect(res.ttftMs).toBe(50);
    expect(res.totalMs).toBe(100);
    expect(res.contextWindow).toBe(200);
    expect(destroyed).toHaveBeenCalledTimes(1);

    // Oversized prompt throws ContextWindowExceededError instead of silently truncating
    await expect(
      ready.generate({
        messages: [{ role: 'user', content: 'Too long' }],
        tools: [],
        estimatedTokens: 999,
      }),
    ).rejects.toBeInstanceOf(ContextWindowExceededError);
  });

  it('WebGPU Gemma stays unloaded until load() is called, reports progress, and streams output', async () => {
    const noGpu = createWebGpuProvider({ hasWebGpu: () => false });
    expect(await noGpu.checkAvailability()).toEqual({
      state: 'unavailable',
      label: 'not available (no WebGPU)',
    });

    const loadWebLlm = vi.fn(async () => ({
      prebuiltAppConfig: {
        model_list: [{ model_id: 'gemma-2-2b-it-q4f16_1-MLC', overrides: { context_window_size: 4096 } }],
      },
      CreateMLCEngine: async (_id: string, cfg?: { initProgressCallback?: (r: { progress: number; text: string }) => void }) => {
        cfg?.initProgressCallback?.({ progress: 0.5, text: 'Fetching weights 50%' });
        cfg?.initProgressCallback?.({ progress: 1, text: 'Ready' });
        return {
          chat: {
            completions: {
              create: async () => ({
                async *[Symbol.asyncIterator]() {
                  yield { choices: [{ delta: { content: '{"line": "Caw!", ' } }] };
                  yield { choices: [{ delta: { content: '"options": ["1", "2", "3"]}' } }] };
                },
              }),
            },
          },
        };
      },
    }));

    let ticks = 0;
    const provider = createWebGpuProvider({
      hasWebGpu: () => true,
      loadWebLlm,
      now: () => (ticks += 30),
    });

    // Before clicking Load: never imports WebLLM
    expect((await provider.checkAvailability()).state).toBe('not-loaded');
    expect(loadWebLlm).not.toHaveBeenCalled();

    const progressEvents: number[] = [];
    const afterLoad = await provider.load?.((p) => progressEvents.push(p.progress));
    expect(loadWebLlm).toHaveBeenCalledTimes(1);
    expect(progressEvents).toContain(0.5);
    expect(afterLoad?.state).toBe('available');

    const res = await provider.generate({
      messages: [{ role: 'user', content: 'Hi' }],
      tools: [],
      estimatedTokens: 100,
    });
    expect(res.rawText).toBe('{"line": "Caw!", "options": ["1", "2", "3"]}');
    expect(res.ttftMs).toBe(30);
    expect(res.totalMs).toBe(60);

    await expect(
      provider.generate({
        messages: [{ role: 'user', content: 'Huge' }],
        tools: [],
        estimatedTokens: 5000,
      }),
    ).rejects.toBeInstanceOf(ContextWindowExceededError);
  });

  it('WebGPU Gemma defaults to the low-resource Gemma 3 1B and offers Load again when the GPU drops the model', async () => {
    expect(WEBGPU_GEMMA_MODELS[0]!.id).toBe('gemma3-1b-it-q4f16_1-MLC');
    let calls = 0;
    const unload = vi.fn(async () => undefined);
    const provider = createWebGpuProvider({
      hasWebGpu: () => true,
      loadWebLlm: async () => ({
        CreateMLCEngine: async () => ({
          unload,
          chat: {
            completions: {
              create: async () => {
                calls += 1;
                throw new Error(
                  calls === 1
                    ? "Failed to execute 'mapAsync' on 'GPUBuffer': Buffer was unmapped before mapping was resolved."
                    : 'Model not loaded before trying to complete ChatCompletionRequest.',
                );
              },
            },
          },
        }),
      }),
    });
    expect(provider.selectedModel?.()).toBe('gemma3-1b-it-q4f16_1-MLC');
    await provider.load?.();
    expect((await provider.checkAvailability()).state).toBe('available');
    const turn = { messages: [{ role: 'user' as const, content: 'Hi' }], tools: [], estimatedTokens: 100 };
    await expect(provider.generate(turn)).rejects.toThrow(ENGINE_LOST_MESSAGE);
    expect(unload).toHaveBeenCalled();
    expect((await provider.checkAvailability()).state).toBe('not-loaded');
    await expect(provider.generate(turn)).rejects.toThrow('click Load first');
  });

  it('tells a lost WebGPU engine from other errors', () => {
    expect(engineLost(new Error("Failed to execute 'mapAsync' on 'GPUBuffer': Buffer was unmapped"))).toBe(true);
    expect(engineLost(Object.assign(new Error('x'), { name: 'ModelNotLoadedError' }))).toBe(true);
    expect(engineLost(new Error('Device was lost. This can happen due to insufficient memory'))).toBe(true);
    expect(engineLost(new Error('Network error'))).toBe(false);
  });

  it('Android Gemini Nano 4 shows app only on the web and runs via plugin on native Android', async () => {
    const web = createAndroidProvider({ getCapacitor: () => undefined });
    expect(await web.checkAvailability()).toEqual({ state: 'app-only', label: 'app only' });

    const calls: unknown[] = [];
    const native = createAndroidProvider({
      getCapacitor: () => ({ isNativePlatform: () => true, getPlatform: () => 'android' }),
      importPlugin: async () => ({
        systemAvailability: async () => ({ status: 'available' }),
        prompt: async (opts) => {
          calls.push(opts);
          return { text: '{"line": "Purr.", "options": ["A", "B", "C"]}' };
        },
      }),
    });
    const avail = await native.checkAvailability();
    expect(avail.state).toBe('available');
    const out = await native.generate({
      messages: [
        { role: 'system', content: 'You are a cat.' },
        { role: 'user', content: 'Hi!' },
      ],
      tools: [],
      estimatedTokens: 50,
    });
    expect(out.rawText).toContain('Purr.');
    expect(calls).toEqual([
      {
        prompt: `Cat: Hi!\n\n${JSON_REMINDER}`,
        instructions: 'You are a cat.',
        options: { temperature: 0.7, maximumOutputTokens: 256 },
      },
    ]);

    const downloading = createAndroidProvider({
      getCapacitor: () => ({ isNativePlatform: () => true, getPlatform: () => 'android' }),
      importPlugin: async () => ({
        systemAvailability: async () => ({ status: 'notready' }),
        prompt: async () => ({ text: '' }),
      }),
    });
    expect((await downloading.checkAvailability()).state).toBe('downloading');
  });
});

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
