/**
 * Android on-device (AICore / Gemini Nano 4) provider via Capacitor's `@capacitor/local-llm`.
 *
 * Feature-detects native Android Capacitor runtime; on the web it reports `"app only"`.
 * Loads `@capacitor/local-llm` behind a runtime dynamic import (and `Capacitor.Plugins.LocalLLM`
 * fallback) so the build works cleanly before issue #700 adds Capacitor to the project.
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

export interface LocalLlmPluginLike {
  getAvailability?(): Promise<{ status?: string; available?: boolean } | string>;
  download?(): Promise<void>;
  prompt(options: {
    prompt: string;
    systemInstruction?: string;
    temperature?: number;
    maxTokens?: number;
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

const PLUGIN_PACKAGE = '@capacitor/local-llm';

function defaultGetCapacitor(): CapacitorGlobalLike | undefined {
  return (globalThis as { Capacitor?: CapacitorGlobalLike }).Capacitor;
}

async function defaultImportPlugin(cap?: CapacitorGlobalLike): Promise<LocalLlmPluginLike | null> {
  if (cap?.Plugins?.LocalLLM) return cap.Plugins.LocalLLM;
  try {
    // Variable specifier with @vite-ignore keeps Vite from failing when Capacitor is not installed yet (#700).
    const mod = (await import(/* @vite-ignore */ PLUGIN_PACKAGE)) as {
      LocalLLM?: LocalLlmPluginLike;
      default?: LocalLlmPluginLike;
    };
    return mod.LocalLLM ?? mod.default ?? null;
  } catch {
    return null;
  }
}

function formatConversationPrompt(messages: readonly ChatMessage[]): {
  systemInstruction: string;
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
    systemInstruction: systemParts.join('\n\n'),
    prompt: turns.join('\n'),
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
      if (typeof plugin.getAvailability !== 'function') {
        return { state: 'available', label: 'ready', contextWindow };
      }
      try {
        const res = await plugin.getAvailability();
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
        if (status === 'downloading') {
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
      const { systemInstruction, prompt } = formatConversationPrompt(input.messages);
      const start = now();
      const response = await plugin.prompt({
        prompt,
        ...(systemInstruction ? { systemInstruction } : {}),
        temperature: 0.7,
        maxTokens: 512,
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
