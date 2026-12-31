import { describe, expect, it, vi } from 'vitest';
import { CHARACTER_AI_KEY, createCharacterAi } from '../../src/app/characterAi';
import { devStore } from '../../src/app/dev';
import { createMuteToggle } from '../../src/presentation/ui/mute';
import { GameSession } from '../../src/app/session';
import { type CharacterId, type DialogueTurn, newGame } from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import type { AiLabApi, LabEvaluateRequest, LabPromptRequest } from '../../src/services/aiLabApi';
import { ContextWindowExceededError, type DialogueModelProvider, type ProviderId } from '../../src/services/aiProvider';
import { DeviceDialogue } from '../../src/services/deviceDialogue';
import type { BackendDialogue } from '../../src/services/dialogue';
import { buildFlags } from '../../vite.config';
import { content } from './fixtures/content';

// Dialogue spec, "Character AI setting" (#702, the Settings menu):
// Selection, persistence, device-first turn flow, fallback on unavailable/error/timeout/unparseable,
// the dialogue panel's model badge, and which models each build offers.

function memoryStorage(): Storage {
  const map = new Map<string, string>();
  return {
    get length() {
      return map.size;
    },
    clear: () => map.clear(),
    getItem: (key) => map.get(key) ?? null,
    key: (index) => [...map.keys()][index] ?? null,
    removeItem: (key) => {
      map.delete(key);
    },
    setItem: (key, value) => {
      map.set(key, String(value));
    },
  };
}

function makeServer(reply: DialogueTurn = { line: 'Server line.', options: [{ text: 'A' }, { text: 'B' }, { text: 'C' }], ended: false }) {
  const turn = vi.fn(async () => reply);
  const compose = vi.fn(async () => ['Line 1']);
  const directWeek = vi.fn(async () => ({ moves: [], news: [] }));
  const composeMemories = vi.fn(async () => ({ lines: ['Mem 1'], score: 4 }));
  const server: Pick<BackendDialogue, 'turn' | 'compose' | 'directWeek' | 'composeMemories' | 'tellStory'> = {
    tellStory: vi.fn(async () => null),
    turn,
    compose,
    directWeek,
    composeMemories,
  };
  return { server, turn, compose, directWeek, composeMemories };
}

function makeApi(overrides: Partial<Pick<AiLabApi, 'prompt' | 'evaluate'>> = {}) {
  const prompt = vi.fn(async (_req: LabPromptRequest) => ({
    messages: [
      { role: 'system' as const, content: 'You are the bartender.' },
      { role: 'user' as const, content: 'Milk please!' },
    ],
    tools: [
      {
        type: 'function' as const,
        function: {
          name: 'fire_trigger',
          description: 'Trigger an event',
          parameters: { type: 'object', properties: { trigger: { type: 'string', enum: ['serve-milk'] } } },
        },
      },
    ],
    offered: ['serve-milk'],
    opening: false,
    done: false,
  }));
  const evaluate = vi.fn(async (req: LabEvaluateRequest) => ({
    parsed: true,
    outcome: {
      line: 'Device milk poured.',
      options: [{ text: 'Thanks' }, { text: 'Cheers' }, { text: 'Later' }],
      ended: false,
      ...(req.tool_calls.length > 0 ? { fired: ['serve-milk'] } : {}),
      mood: 'smug' as const,
      gesture: 'nod' as const,
      debug: { brief: 'You are the bartender.', offered: ['serve-milk'], settled: [], done: false, by_model: true },
    },
    fired: req.tool_calls.length > 0 ? ['serve-milk'] : [],
    rejected_tool_calls: [],
    offered: ['serve-milk'],
    opening: false,
    history: [
      { speaker: 'cat' as const, text: 'Milk please!' },
      { speaker: 'character' as const, text: 'Device milk poured.' },
    ],
  }));
  return {
    api: { prompt: overrides.prompt ?? prompt, evaluate: overrides.evaluate ?? evaluate },
    prompt,
    evaluate,
  };
}

function makeDeviceProvider(
  id: Exclude<ProviderId, 'server'>,
  overrides: Partial<DialogueModelProvider> = {},
): DialogueModelProvider {
  return {
    id,
    name: `Mock ${id}`,
    kind: 'device',
    checkAvailability: async () => ({ state: 'available', label: 'ready', contextWindow: 4096 }),
    generate: async () => ({
      rawText: JSON.stringify({
        line: 'Device milk poured.',
        options: ['Thanks', 'Cheers', 'Later'],
        tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
      }),
      ttftMs: 12,
      totalMs: 42,
    }),
    ...overrides,
  };
}

describe('Character AI setting: selection & persistence', () => {
  it('defaults to offline, persists selection in localStorage, and clears key when back to offline', () => {
    const storage = memoryStorage();
    const providers = { chrome: makeDeviceProvider('chrome') };
    const ai = createCharacterAi({ drafts: false, app: false }, { storage, providers });
    expect(ai.selected()).toBe('offline');

    ai.select('chrome');
    expect(ai.selected()).toBe('chrome');
    expect(storage.getItem(CHARACTER_AI_KEY)).toBe('chrome');

    // A fresh instance reads the persisted choice.
    const reloaded = createCharacterAi({ drafts: false, app: false }, { storage, providers });
    expect(reloaded.selected()).toBe('chrome');

    // Invalid ids, and models this build doesn't offer, are ignored.
    reloaded.select('bogus');
    reloaded.select('webgpu');
    expect(reloaded.selected()).toBe('chrome');

    // A choice kept from a build that offered it falls back to Offline where it isn't offered.
    expect(createCharacterAi({ drafts: false, app: false }, { storage, providers: {} }).selected()).toBe('offline');

    // Returning to offline removes the stored key.
    reloaded.select('offline');
    expect(reloaded.selected()).toBe('offline');
    expect(storage.getItem(CHARACTER_AI_KEY)).toBeNull();
  });

  it('probes availability, disables unavailable options with reasons, and supports loading loadable models', async () => {
    let loaded = false;
    const webgpu = makeDeviceProvider('webgpu', {
      requiresExplicitLoad: true,
      checkAvailability: async () =>
        loaded
          ? { state: 'available', label: 'ready', contextWindow: 4096 }
          : { state: 'not-loaded', label: 'not loaded (click Load)', contextWindow: 4096 },
      load: async (onProgress) => {
        onProgress?.({ progress: 0.5, text: 'Downloading 50%' });
        loaded = true;
        return { state: 'available', label: 'ready', contextWindow: 4096 };
      },
    });
    const chrome = makeDeviceProvider('chrome', {
      checkAvailability: async () => ({ state: 'unavailable', label: 'not available (no Prompt API)' }),
    });
    const android = makeDeviceProvider('android', {
      checkAvailability: async () => ({ state: 'app-only', label: 'app only' }),
    });

    const ai = createCharacterAi(
      { drafts: true, app: false },
      {
        storage: memoryStorage(),
        providers: { chrome, webgpu, android },
      },
    );

    const before = await ai.options();
    expect(before).toEqual([
      { id: 'offline', label: 'Offline (written chats)', available: true },
      { id: 'server', label: 'AI chat', available: true },
      { id: 'chrome', label: 'Browser', available: false, reason: 'no Prompt API' },
      { id: 'webgpu', label: 'WebGPU Gemma', available: true, loadable: true, reason: 'not loaded' },
      { id: 'android', label: 'On-device', available: false, reason: 'Android app only' },
    ]);

    const updates: string[] = [];
    const after = await ai.load!('webgpu', (text) => updates.push(text));
    expect(updates).toEqual(['Downloading 50%']);
    expect(after.find((o) => o.id === 'webgpu')).toEqual({ id: 'webgpu', label: 'WebGPU Gemma', available: true });
  });
});

describe('DeviceDialogue: device turn flow and server fallback', () => {
  it('calls server directly with no source badge when Server is selected', async () => {
    const { server, turn } = makeServer();
    const { api, prompt, evaluate } = makeApi();
    const chrome = makeDeviceProvider('chrome');
    const generateSpy = vi.spyOn(chrome, 'generate');

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome },
      selected: () => 'server',
    });

    const res = await dialogue.turn('bartender', 'Hi.', []);
    expect(res.line).toBe('Server line.');
    expect(res.source).toBeUndefined();
    expect(turn).toHaveBeenCalledTimes(1);
    expect(prompt).not.toHaveBeenCalled();
    expect(evaluate).not.toHaveBeenCalled();
    expect(generateSpy).not.toHaveBeenCalled();
  });

  it('routes device turns through /dialogue/prompt (use_store) -> model -> /dialogue/evaluate (record)', async () => {
    const { server, turn } = makeServer();
    const { api, prompt, evaluate } = makeApi();
    const chrome = makeDeviceProvider('chrome');

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome },
      selected: () => 'chrome',
    });

    const res = await dialogue.turn('bartender', 'Milk please!', ['broken-guitar']);
    expect(turn).not.toHaveBeenCalled();
    expect(prompt).toHaveBeenCalledWith(
      expect.objectContaining({ character: 'bartender', reply: 'Milk please!', use_store: true }),
    );
    expect(evaluate).toHaveBeenCalledWith(
      expect.objectContaining({
        character: 'bartender',
        reply: 'Milk please!',
        record: true,
        tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
      }),
    );
    expect(res.line).toBe('Device milk poured.');
    expect(res.fired).toEqual(['serve-milk']);
    expect(res.mood).toBe('smug');
    expect(res.gesture).toBe('nod');
    expect(res.source).toEqual({ model: 'Browser' });
  });

  it("keeps a device turn's leave and show marks, so the game plays them and doesn't send them to the model", async () => {
    const { server } = makeServer();
    const { api } = makeApi({
      evaluate: vi.fn(async () => ({
        parsed: true,
        outcome: {
          line: 'Anything else?',
          options: [{ text: 'Look at this.', show: 'broken-guitar' }, { text: 'What?' }, { text: "I'll be off.", leave: true }],
          ended: false,
        },
        fired: [],
        rejected_tool_calls: [],
        offered: [],
        opening: false,
        history: [],
      })),
    });
    const dialogue = new DeviceDialogue({ game: null, server, api, providers: { chrome: makeDeviceProvider('chrome') }, selected: () => 'chrome' });
    const res = await dialogue.turn('bartender', 'Hi', ['broken-guitar']);
    expect(res.options).toEqual([{ text: 'Look at this.', show: 'broken-guitar' }, { text: 'What?' }, { text: "I'll be off.", leave: true }]);
  });

  it('falls back to server when device model is unavailable or not loaded', async () => {
    const { server, turn } = makeServer();
    const { api, prompt } = makeApi();
    const android = makeDeviceProvider('android', {
      checkAvailability: async () => ({ state: 'app-only', label: 'app only' }),
    });

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { android },
      selected: () => 'android',
    });

    const res = await dialogue.turn('bartender', 'Hi.', []);
    expect(turn).toHaveBeenCalledTimes(1);
    expect(prompt).not.toHaveBeenCalled();
    expect(res.line).toBe('Server line.');
    expect(res.source).toEqual({ model: 'Server', fallback: 'On-device: Android app only' });
  });

  it('falls back to server when device model throws an error or exceeds context window', async () => {
    const { server } = makeServer();
    const { api } = makeApi();
    const failing = makeDeviceProvider('chrome', {
      generate: async () => {
        throw new Error('GPU context lost');
      },
    });
    const dialogueErr = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome: failing },
      selected: () => 'chrome',
    });
    const errRes = await dialogueErr.turn('bartender', 'Hi.', []);
    expect(errRes.source).toEqual({ model: 'Server', fallback: 'Browser: GPU context lost' });

    const oversized = makeDeviceProvider('webgpu', {
      generate: async () => {
        throw new ContextWindowExceededError(5200, 4096);
      },
    });
    const dialogueCtx = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { webgpu: oversized },
      selected: () => 'webgpu',
    });
    const ctxRes = await dialogueCtx.turn('bartender', 'Hi.', []);
    expect(ctxRes.source).toEqual({
      model: 'Server',
      fallback: 'WebGPU Gemma: prompt too long (5200/4096 tokens)',
    });
  });

  it('falls back to server when device model times out and aborts the generation signal', async () => {
    const { server, turn } = makeServer();
    const { api } = makeApi();
    let aborted = false;
    const slow = makeDeviceProvider('chrome', {
      generate: async ({ signal }) =>
        new Promise((_resolve, reject) => {
          signal?.addEventListener('abort', () => {
            aborted = true;
            reject(new Error('aborted'));
          });
        }),
    });

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome: slow },
      selected: () => 'chrome',
      timeoutMs: 25,
    });

    const res = await dialogue.turn('bartender', 'Hi.', []);
    expect(aborted).toBe(true);
    expect(turn).toHaveBeenCalledTimes(1);
    expect(res.source).toEqual({ model: 'Server', fallback: 'Browser: timed out' });
  });

  it('falls back to server when device output does not parse on /dialogue/evaluate', async () => {
    const { server, turn } = makeServer();
    const { api } = makeApi({
      evaluate: vi.fn(async () => ({
        parsed: false,
        outcome: { line: 'Canned.', options: [], ended: true, reason: 'unavailable' as const },
        fired: [],
        rejected_tool_calls: [],
        offered: [],
        opening: false,
        history: [],
      })),
    });
    const chrome = makeDeviceProvider('chrome', {
      generate: async () => ({ rawText: 'Sorry, I forgot JSON!', ttftMs: 5, totalMs: 10 }),
    });

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome },
      selected: () => 'chrome',
    });

    const res = await dialogue.turn('bartender', 'Hi.', []);
    expect(turn).toHaveBeenCalledTimes(1);
    expect(res.line).toBe('Server line.');
    expect(res.source).toEqual({ model: 'Server', fallback: 'Browser: output did not parse: No JSON object found in model output' });
  });

  it('delegates song composition and week direction directly to server', async () => {
    const { server, compose, directWeek, composeMemories } = makeServer();
    const { api } = makeApi();
    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: {},
      selected: () => 'chrome',
    });

    await dialogue.compose([], {} as never);
    await dialogue.directWeek({} as never, {} as never);
    await dialogue.composeMemories([], {} as never);
    expect(compose).toHaveBeenCalledTimes(1);
    expect(directWeek).toHaveBeenCalledTimes(1);
    expect(composeMemories).toHaveBeenCalledTimes(1);
  });
});

describe('Settings menu Character AI selector & dialogue panel badge', () => {
  it('renders Character AI radios, disables unavailable options with reason, and lets user select or load', async () => {
    let choice = 'server';
    const loadSpy = vi.fn(async () => [
      { id: 'server', label: 'Server', available: true },
      { id: 'chrome', label: 'Browser', available: true },
      { id: 'webgpu', label: 'WebGPU Gemma', available: true },
      { id: 'android', label: 'On-device', available: false, reason: 'Android app only' },
    ]);
    const sound = { muted: () => false, setMuted: () => {} };
    const { settings: dev } = createMuteToggle(document, sound, {
        selected: () => choice,
        select: (id) => {
          choice = id;
        },
        options: async () => [
          { id: 'server', label: 'Server', available: true },
          { id: 'chrome', label: 'Browser', available: true },
          { id: 'webgpu', label: 'WebGPU Gemma', available: true, loadable: true, reason: 'not loaded' },
          { id: 'android', label: 'On-device', available: false, reason: 'Android app only' },
        ],
        load: loadSpy,
    });
    expect(dev.querySelector('.audio-settings-toggle')?.getAttribute('aria-label')).toBe('Settings');

    await vi.waitFor(() => {
      expect(dev.querySelectorAll('.character-ai-options input[type="radio"]')).toHaveLength(4);
    });

    const androidRadio = dev.querySelector<HTMLInputElement>('input[value="android"]')!;
    expect(androidRadio.disabled).toBe(true);
    expect(androidRadio.closest('li')?.textContent).toContain('Android app only');

    const chromeRadio = dev.querySelector<HTMLInputElement>('input[value="chrome"]')!;
    expect(chromeRadio.disabled).toBe(false);
    chromeRadio.checked = true;
    chromeRadio.dispatchEvent(new Event('change'));
    expect(choice).toBe('chrome');

    const loadBtn = dev.querySelector<HTMLButtonElement>('.character-ai-load')!;
    loadBtn.click();
    await vi.waitFor(() => expect(loadSpy).toHaveBeenCalledWith('webgpu', expect.any(Function)));
  });

  it('shows dev-only badge on dialogue panel for device and fallback turns, and hides it when source is absent', async () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let nextTurn: DialogueTurn = {
      line: 'Local answer.',
      options: [{ text: 'Nice' }, { text: 'Cool' }, { text: 'Bye' }],
      ended: false,
      source: { model: 'Browser' },
    };
    const panel = createDialoguePanel(
      document,
      session,
      { turn: async () => nextTurn },
      { left: () => {} },
    );

    session.dispatch({ type: 'begin', talk: 'busker' as CharacterId });
    await vi.waitFor(() => {
      expect(panel.element.querySelector('.dialogue-line')?.textContent).toBe('Local answer.');
    });

    const badge = panel.element.querySelector<HTMLElement>('.dialogue-source')!;
    expect(badge.hidden).toBe(false);
    expect(badge.textContent).toBe('Browser');
    expect(badge.classList.contains('fallback')).toBe(false);

    // Next turn falls back to server.
    nextTurn = {
      line: 'Server rescue.',
      options: [{ text: 'Okay' }, { text: 'Sure' }, { text: 'Bye' }],
      ended: false,
      source: { model: 'Server', fallback: 'Browser: timed out' },
    };
    panel.element.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.waitFor(() => {
      expect(panel.element.querySelector('.dialogue-line')?.textContent).toBe('Server rescue.');
    });
    expect(badge.hidden).toBe(false);
    expect(badge.textContent).toBe('Server (fallback: Browser: timed out)');
    expect(badge.classList.contains('fallback')).toBe(true);

    // Turn without source (production or default server) hides the badge.
    nextTurn = {
      line: 'Plain server turn.',
      options: [{ text: 'A' }, { text: 'B' }, { text: 'C' }],
      ended: false,
    };
    panel.element.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.waitFor(() => {
      expect(panel.element.querySelector('.dialogue-line')?.textContent).toBe('Plain server turn.');
    });
    expect(badge.hidden).toBe(true);
  });
});

describe('Which models each build offers', () => {
  it('offers Server, Chrome and Offline everywhere, On-device in the app, and WebGPU Gemma only with dev tools', async () => {
    const ids = async (build: { drafts: boolean; app: boolean }) =>
      (await createCharacterAi(build, { storage: memoryStorage() }).options()).map((o) => o.id);
    expect(await ids({ drafts: false, app: false })).toEqual(['offline', 'server', 'chrome']);
    expect(await ids({ drafts: false, app: true })).toEqual(['offline', 'server', 'chrome', 'android']);
    expect(await ids({ drafts: true, app: false })).toEqual(['offline', 'server', 'chrome', 'webgpu', 'android']);
    expect(devStore(false)).toBeUndefined();
    expect(buildFlags({ CF_PAGES: '1' }).__DRAFTS__).toBe(false);
    expect(buildFlags({ PUNLAND_APP: '1' }).__DRAFTS__).toBe(false);
  });
});
