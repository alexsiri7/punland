import { describe, expect, it, vi } from 'vitest';
import type { AiLabApi, LabEvaluateRequest, LabPromptRequest } from '../../src/services/aiLabApi';
import { type DialogueModelProvider, type ToolDefinition, parseDeviceOutput } from '../../src/services/aiProvider';
import { DeviceDialogue } from '../../src/services/deviceDialogue';
import type { BackendDialogue } from '../../src/services/dialogue';

const FIRE_TOOL: ToolDefinition = {
  type: 'function',
  function: {
    name: 'fire_trigger',
    description: 'Fire trigger',
    parameters: {
      type: 'object',
      properties: {
        trigger: { type: 'string', enum: ['serve-milk', 'give:join'] },
        instrument: { type: 'string', enum: ['guitar', 'bass'] },
      },
      required: ['trigger'],
    },
  },
};

describe('DeviceDialogue compact prompt mode & structured device output', () => {
  it('sends compact: true to /dialogue/prompt and /dialogue/evaluate when running on-device AI', async () => {
    const server: Pick<BackendDialogue, 'turn' | 'compose' | 'directWeek' | 'composeMemories' | 'tellStory'> = {
      turn: vi.fn(async () => ({ line: 'Server.', options: [], ended: true })),
      compose: vi.fn(async () => null),
      directWeek: vi.fn(async () => null),
      composeMemories: vi.fn(async () => null),
      tellStory: vi.fn(async () => null),
    };
    const prompt = vi.fn(async (_req: LabPromptRequest) => ({
      messages: [
        { role: 'system' as const, content: 'Compact brief.' },
        { role: 'user' as const, content: 'Hi.' },
      ],
      tools: [FIRE_TOOL],
      offered: ['serve-milk'],
      opening: false,
      done: false,
    }));
    const evaluate = vi.fn(async (_req: LabEvaluateRequest) => ({
      parsed: true,
      outcome: {
        line: 'One milk.',
        options: [{ text: 'Thanks' }, { text: 'Cool' }, { text: 'Bye', leave: true }],
        ended: false,
        fired: ['serve-milk'],
      },
      fired: ['serve-milk'],
      rejected_tool_calls: [],
      offered: ['serve-milk'],
      opening: false,
      history: [],
    }));
    const api: Pick<AiLabApi, 'prompt' | 'evaluate'> = { prompt, evaluate };
    const chrome: DialogueModelProvider = {
      id: 'chrome',
      name: 'Chrome',
      kind: 'device',
      checkAvailability: async () => ({ state: 'available', label: 'ready', contextWindow: 4096 }),
      generate: async () => ({
        rawText: JSON.stringify({
          line: 'One milk.',
          options: [
            { text: 'Thanks', kind: 'talk' },
            { text: 'Cool', kind: 'talk' },
            { text: 'Bye', kind: 'leave' },
          ],
          triggers: [{ id: 'serve-milk' }],
        }),
        ttftMs: 5,
        totalMs: 15,
      }),
    };

    const dialogue = new DeviceDialogue({
      game: null,
      server,
      api,
      providers: { chrome },
      selected: () => 'chrome',
    });

    const res = await dialogue.turn('bartender', 'Milk please!', []);
    expect(res.line).toBe('One milk.');
    expect(res.fired).toEqual(['serve-milk']);
    expect(prompt).toHaveBeenCalledWith(expect.objectContaining({ use_store: true, compact: true }));
    expect(evaluate).toHaveBeenCalledWith(
      expect.objectContaining({
        record: true,
        compact: true,
        tool_calls: [{ name: 'fire_trigger', arguments: { trigger: 'serve-milk' } }],
      }),
    );
  });

  it('parseDeviceOutput preserves structured option action metadata and extracts inline triggers', () => {
    const raw = JSON.stringify({
      line: 'Count me in!',
      options: [
        { text: 'Who are you?', kind: 'name' },
        { text: 'Look at this.', kind: 'show', item: 'Guitar' },
        { text: 'See ya.', kind: 'leave' },
      ],
      triggers: [{ id: 'give:join', instrument: 'bass' }],
    });
    const parsed = parseDeviceOutput(raw, [FIRE_TOOL]);
    expect(parsed.jsonParsed).toBe(true);
    expect(parsed.toolCalls).toEqual([
      { name: 'fire_trigger', arguments: { trigger: 'give:join', instrument: 'bass' } },
    ]);
    const normalized = JSON.parse(parsed.textForEvaluate) as { options: unknown[] };
    expect(normalized.options).toEqual([
      { text: 'Who are you?', kind: 'name' },
      { text: 'Look at this.', kind: 'show', item: 'Guitar' },
      { text: 'See ya.', kind: 'leave' },
    ]);
  });
});
