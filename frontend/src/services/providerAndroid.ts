/**
 * Android on-device (AICore / Gemini Nano 4) provider via Capacitor's `@capacitor/local-llm`.
 *
 * Feature-detects native Android Capacitor runtime; on the web it reports `"app only"`.
 * Dynamically imports `@capacitor/local-llm` so web bundles never pull it in eagerly, and calls
 * the plugin's real v2 API (`systemAvailability`, `download`, `prompt` with `instructions` and
 * `options: { temperature, maximumOutputTokens }`) with compatibility fallbacks for test mocks.
 */

import {
  type ChatMessage,
  ContextWindowExceededError,
  type DialogueModelProvider,
  type LoadProgress,
  type ProviderAvailability,
  type ProviderGenerateInput,
  type ProviderGenerateResult,
} from './aiProvider';

/** Known AICore / Gemini Nano prompt window in tokens. */
export const ANDROID_NANO_CONTEXT_WINDOW = 4096;

/** Maximum output tokens accepted by `@capacitor/local-llm` on Android (1..256). */
export const ANDROID_NANO_MAX_OUTPUT_TOKENS = 256;

export interface LocalLlmPluginLike {
  systemAvailability?(): Promise<{ status?: string; available?: boolean } | string>;
  getAvailability?(): Promise<{ status?: string; available?: boolean } | string>;
  download?(): Promise<void>;
  prompt(options: {
    prompt: string;
    instructions?: string;
    options?: {
      temperature?: number;
      maximumOutputTokens?: number;
    };
  }): Promise<{ text?: string; response?: string } | string>;
}

export interface CapacitorGlobalLike {
  isNativePlatform?(): boolean;
  getPlatform?(): string;
  Plugins?: { LocalLLM?: LocalLlmPluginLike };
}

export interface AndroidProviderOptions {
  getCapacitor?: () => CapacitorGlobalLike | undefined;
  importPlugin?: () => Promise<LocalLlmPluginLike | null>;
  now?: () => number;
  contextWindow?: number;
}

function defaultGetCapacitor(): CapacitorGlobalLike | undefined {
  return (globalThis as { Capacitor?: CapacitorGlobalLike }).Capacitor;
}

async function defaultImportPlugin(cap?: CapacitorGlobalLike): Promise<LocalLlmPluginLike | null> {
  if (cap?.Plugins?.LocalLLM) return cap.Plugins.LocalLLM;
  try {
    const mod = await import('@capacitor/local-llm');
    return (mod.LocalLLM as LocalLlmPluginLike | undefined) ?? null;
  } catch {
    return null;
  }
}

/** The last thing Gemini Nano reads: answer with the JSON object, nothing else. */
export const JSON_REMINDER =
  'Answer now as the character, with only the JSON object ({"line": ..., "options": [three replies], "mood": ...}): no other text, no code fence.';

function formatConversationPrompt(messages: readonly ChatMessage[]): {
  instructions: string;
  prompt: string;
} {
  const systemParts: string[] = [];
  const turns: string[] = [];
  for (const msg of messages) {
    if (msg.role === 'system') {
      systemParts.push(msg.content);
    } else if (msg.role === 'user') {
      turns.push(`Cat: ${msg.content}`);
    } else {
      turns.push(`Character: ${msg.content}`);
    }
  }
  return {
    instructions: systemParts.join('\n\n'),
    // `@capacitor/local-llm` requires a non-blank prompt string. A small model loses the format its
    // long instructions asked for by the end of them, so the prompt ends by asking again.
    prompt: `${turns.join('\n').trim() || 'Begin the conversation.'}\n\n${JSON_REMINDER}`,
  };
}

export function createAndroidProvider(options: AndroidProviderOptions = {}): DialogueModelProvider {
  const getCapacitor = options.getCapacitor ?? defaultGetCapacitor;
  const now = options.now ?? (() => performance.now());
  const contextWindow = options.contextWindow ?? ANDROID_NANO_CONTEXT_WINDOW;

  const isAndroidNative = (): boolean => {
    const cap = getCapacitor();
    return Boolean(cap?.isNativePlatform?.() && cap.getPlatform?.() === 'android');
  };

  const resolvePlugin = async (): Promise<LocalLlmPluginLike | null> => {
    if (options.importPlugin) return options.importPlugin();
    return defaultImportPlugin(getCapacitor());
  };

  return {
    id: 'android',
    name: 'Android On-Device (Gemini Nano 4)',
    kind: 'device',

    async checkAvailability(): Promise<ProviderAvailability> {
      if (!isAndroidNative()) {
        return { state: 'app-only', label: 'app only' };
      }
      const plugin = await resolvePlugin();
      if (!plugin) {
        return { state: 'unavailable', label: 'not available (@capacitor/local-llm not installed)' };
      }
      const checkFn = plugin.systemAvailability ?? plugin.getAvailability;
      if (typeof checkFn !== 'function') {
        return { state: 'available', label: 'ready', contextWindow };
      }
      try {
        const res = await checkFn.call(plugin);
        const status =
          typeof res === 'string'
            ? res
            : typeof res.status === 'string'
              ? res.status
              : res.available
                ? 'available'
                : 'unavailable';
        if (status === 'available' || status === 'ready') {
          return { state: 'available', label: 'ready', contextWindow };
        }
        if (status === 'downloadable') {
          return { state: 'downloadable', label: 'not available (downloadable)', contextWindow };
        }
        if (status === 'downloading' || status === 'notready') {
          return { state: 'downloading', label: 'not available (downloading)', contextWindow };
        }
        return { state: 'unavailable', label: `not available (${status})`, contextWindow };
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        return { state: 'unavailable', label: `not available (${msg})` };
      }
    },

    async load(onProgress?: (progress: LoadProgress) => void): Promise<ProviderAvailability> {
      if (!isAndroidNative()) {
        return { state: 'app-only', label: 'app only' };
      }
      const plugin = await resolvePlugin();
      if (!plugin) {
        return { state: 'unavailable', label: 'not available (@capacitor/local-llm not installed)' };
      }
      if (typeof plugin.download === 'function') {
        onProgress?.({ progress: 0.1, text: 'Requesting AICore model download...' });
        await plugin.download();
        onProgress?.({ progress: 1, text: 'AICore model ready' });
      }
      return this.checkAvailability();
    },

    async generate(input: ProviderGenerateInput): Promise<ProviderGenerateResult> {
      if (!isAndroidNative()) {
        throw new Error('Android on-device model is app only');
      }
      const plugin = await resolvePlugin();
      if (!plugin) {
        throw new Error('@capacitor/local-llm is not installed');
      }
      if (input.estimatedTokens > contextWindow) {
        throw new ContextWindowExceededError(input.estimatedTokens, contextWindow);
      }
      const { instructions, prompt } = formatConversationPrompt(input.messages);
      const start = now();
      const response = await plugin.prompt({
        prompt,
        ...(instructions ? { instructions } : {}),
        options: {
          temperature: 0.7,
          maximumOutputTokens: ANDROID_NANO_MAX_OUTPUT_TOKENS,
        },
      });
      const totalMs = Math.max(0, Math.round(now() - start));
      const rawText =
        typeof response === 'string'
          ? response
          : typeof response.text === 'string'
            ? response.text
            : typeof response.response === 'string'
              ? response.response
              : '';
      return {
        rawText,
        ttftMs: null,
        totalMs,
        contextWindow,
      };
    },
  };
}
