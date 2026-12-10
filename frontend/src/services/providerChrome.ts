/**
 * Chrome built-in AI provider: the Prompt API (`LanguageModel` global, Gemini Nano) in desktop Chrome.
 *
 * Feature-detects `globalThis.LanguageModel`, reports exact availability status when not ready,
 * exposes `inputQuota` (context window) and refuses oversized prompts instead of silently truncating,
 * and streams replies via `promptStreaming` to measure TTFT and total time.
 */

import {
  ContextWindowExceededError,
  type DialogueModelProvider,
  type LoadProgress,
  type ProviderAvailability,
  type ProviderGenerateInput,
  type ProviderGenerateResult,
} from './aiProvider';

export interface ChromePromptMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface ChromeDownloadProgressEvent {
  loaded?: number;
  total?: number;
}

export interface ChromeDownloadMonitor {
  addEventListener(type: 'downloadprogress', listener: (event: ChromeDownloadProgressEvent) => void): void;
}

export interface ChromeExpectedIo {
  type: 'text';
  languages: string[];
}

/** The game talks in English: Chrome asks pages to name the languages in and out (Prompt API docs). */
export const CHROME_LANGUAGES: { expectedInputs: ChromeExpectedIo[]; expectedOutputs: ChromeExpectedIo[] } = {
  expectedInputs: [{ type: 'text', languages: ['en'] }],
  expectedOutputs: [{ type: 'text', languages: ['en'] }],
};

export interface ChromeLanguageModelCreateOptions {
  expectedInputs?: ChromeExpectedIo[];
  expectedOutputs?: ChromeExpectedIo[];
  initialPrompts?: ChromePromptMessage[];
  systemPrompt?: string;
  monitor?: (monitor: ChromeDownloadMonitor) => void;
  signal?: AbortSignal;
}

export interface ChromeLanguageModelInstance {
  readonly inputQuota?: number;
  readonly contextWindow?: number;
  readonly inputUsage?: number;
  readonly contextUsage?: number;
  measureInputUsage?(input: string): Promise<number>;
  prompt(input: string, options?: { signal?: AbortSignal }): Promise<string>;
  promptStreaming?(input: string, options?: { signal?: AbortSignal }): AsyncIterable<string> | ReadableStream<string>;
  destroy?(): void;
}

export interface ChromeLanguageModelStatic {
  availability(options?: Record<string, unknown>): Promise<string>;
  create(options?: ChromeLanguageModelCreateOptions): Promise<ChromeLanguageModelInstance>;
}

export interface ChromeProviderOptions {
  /** Override for unit tests; defaults to `globalThis.LanguageModel`. */
  getApi?: () => ChromeLanguageModelStatic | undefined;
  now?: () => number;
}

function defaultGetApi(): ChromeLanguageModelStatic | undefined {
  return (globalThis as { LanguageModel?: ChromeLanguageModelStatic }).LanguageModel;
}

async function* iterateStream(stream: AsyncIterable<string> | ReadableStream<string>): AsyncIterable<string> {
  if (typeof (stream as AsyncIterable<string>)[Symbol.asyncIterator] === 'function') {
    for await (const chunk of stream as AsyncIterable<string>) {
      yield chunk;
    }
    return;
  }
  const reader = (stream as ReadableStream<string>).getReader();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (typeof value === 'string') yield value;
    }
  } finally {
    reader.releaseLock();
  }
}

export function createChromeProvider(options: ChromeProviderOptions = {}): DialogueModelProvider {
  const getApi = options.getApi ?? defaultGetApi;
  const now = options.now ?? (() => performance.now());
  let cachedQuota: number | undefined;

  const availabilityWithQuota = (state: ProviderAvailability['state'], label: string): ProviderAvailability =>
    cachedQuota !== undefined ? { state, label, contextWindow: cachedQuota } : { state, label };

  return {
    id: 'chrome',
    name: 'Chrome Built-in AI (Gemini Nano)',
    kind: 'device',

    async checkAvailability(): Promise<ProviderAvailability> {
      const api = getApi();
      if (!api || typeof api.availability !== 'function') {
        return { state: 'unavailable', label: 'not available (no Prompt API)' };
      }
      try {
        const status = await api.availability(CHROME_LANGUAGES);
        if (status === 'available' || status === 'readily') {
          return availabilityWithQuota('available', 'ready');
        }
        if (status === 'downloadable' || status === 'after-download') {
          return availabilityWithQuota('downloadable', `not available (${status})`);
        }
        if (status === 'downloading') {
          return availabilityWithQuota('downloading', 'not available (downloading)');
        }
        return availabilityWithQuota('unavailable', `not available (${status})`);
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        return { state: 'unavailable', label: `not available (${message})` };
      }
    },

    async load(onProgress?: (progress: LoadProgress) => void): Promise<ProviderAvailability> {
      const api = getApi();
      if (!api || typeof api.create !== 'function') {
        return { state: 'unavailable', label: 'not available (no Prompt API)' };
      }
      const instance = await api.create({
        ...CHROME_LANGUAGES,
        monitor(monitor) {
          monitor.addEventListener('downloadprogress', (event) => {
            const loaded = event.loaded ?? 0;
            const total = event.total ?? 1;
            const fraction = total > 0 ? Math.min(1, Math.max(0, loaded / total)) : 0;
            onProgress?.({
              progress: fraction,
              text: `Downloading Gemini Nano (${Math.round(fraction * 100)}%)`,
            });
          });
        },
      });
      const quota = instance.inputQuota ?? instance.contextWindow;
      if (typeof quota === 'number' && quota > 0) cachedQuota = quota;
      instance.destroy?.();
      return this.checkAvailability();
    },

    async generate(input: ProviderGenerateInput): Promise<ProviderGenerateResult> {
      const api = getApi();
      if (!api || typeof api.create !== 'function') {
        throw new Error('Chrome Prompt API (LanguageModel) is not available in this browser');
      }
      if (cachedQuota !== undefined && input.estimatedTokens > cachedQuota) {
        throw new ContextWindowExceededError(input.estimatedTokens, cachedQuota);
      }

      const messages = input.messages;
      if (messages.length === 0) throw new Error('No messages to send');
      const last = messages[messages.length - 1]!;
      const initialPrompts: ChromePromptMessage[] = messages.slice(0, -1).map((m) => ({
        role: m.role,
        content: m.content,
      }));

      const start = now();
      const createOpts: ChromeLanguageModelCreateOptions = {
        ...CHROME_LANGUAGES,
        ...(initialPrompts.length > 0 ? { initialPrompts } : {}),
        ...(input.signal ? { signal: input.signal } : {}),
      };
      const instance = await api.create(createOpts);
      try {
        const quota = instance.inputQuota ?? instance.contextWindow;
        if (typeof quota === 'number' && quota > 0) cachedQuota = quota;

        // Check actual/estimated input usage against inputQuota before prompting so we never silently truncate.
        let measuredUsage: number | undefined;
        const baseUsage = instance.inputUsage ?? instance.contextUsage ?? 0;
        if (typeof instance.measureInputUsage === 'function') {
          try {
            measuredUsage = baseUsage + (await instance.measureInputUsage(last.content));
          } catch {
            measuredUsage = undefined;
          }
        }
        const effectiveTokens = measuredUsage ?? input.estimatedTokens;
        if (typeof quota === 'number' && quota > 0 && effectiveTokens > quota) {
          throw new ContextWindowExceededError(effectiveTokens, quota);
        }

        let rawText = '';
        let ttftMs: number | null = null;
        if (typeof instance.promptStreaming === 'function') {
          const stream = instance.promptStreaming(last.content, input.signal ? { signal: input.signal } : undefined);
          for await (const chunk of iterateStream(stream)) {
            if (!chunk) continue;
            if (ttftMs === null) ttftMs = Math.max(0, Math.round(now() - start));
            // Support both cumulative chunks (earlier Chrome builds) and incremental delta chunks.
            rawText = rawText.length > 0 && chunk.startsWith(rawText) ? chunk : rawText + chunk;
            input.onChunk?.(rawText);
          }
        } else {
          rawText = await instance.prompt(last.content, input.signal ? { signal: input.signal } : undefined);
          ttftMs = Math.max(0, Math.round(now() - start));
          input.onChunk?.(rawText);
        }
        const totalMs = Math.max(0, Math.round(now() - start));
        const finalUsage = instance.inputUsage ?? instance.contextUsage ?? measuredUsage;
        return {
          rawText,
          ttftMs,
          totalMs,
          ...(typeof quota === 'number' && quota > 0 ? { contextWindow: quota } : {}),
          ...(typeof finalUsage === 'number' && finalUsage > 0 ? { inputUsage: finalUsage } : {}),
        };
      } finally {
        instance.destroy?.();
      }
    },
  };
}
