/**
 * WebGPU on-device Gemma provider powered by WebLLM (`@mlc-ai/web-llm`).
 *
 * Never downloads weights automatically: stays in `not-loaded` until the tester explicitly clicks
 * Load, then dynamically imports `@mlc-ai/web-llm` (keeping it completely out of the main game
 * bundle) and streams download progress and completions.
 */

import {
  ContextWindowExceededError,
  type DialogueModelProvider,
  type LoadProgress,
  type ProviderAvailability,
  type ProviderGenerateInput,
  type ProviderGenerateResult,
  type ProviderModelOption,
} from './aiProvider';

/** Small Gemma models from WebLLM's prebuiltAppConfig (ordered with Gemma 2 2B as the default). */
export const WEBGPU_GEMMA_MODELS: readonly ProviderModelOption[] = [
  { id: 'gemma-2-2b-it-q4f16_1-MLC', label: 'Gemma 2 2B (q4f16, ~1.9 GB)', contextWindow: 4096 },
  { id: 'gemma3-1b-it-q4f16_1-MLC', label: 'Gemma 3 1B (q4f16, ~0.7 GB)', contextWindow: 4096 },
  { id: 'gemma-4-E2B-it-q4f16_1-MLC', label: 'Gemma 4 E2B (q4f16, ~3.4 GB)', contextWindow: 4096 },
  { id: 'gemma-2-2b-it-q4f32_1-MLC', label: 'Gemma 2 2B (q4f32, ~2.5 GB)', contextWindow: 4096 },
];

export interface WebLlmChunk {
  choices?: Array<{ delta?: { content?: string | null } }>;
}

export interface WebLlmEngineLike {
  chat: {
    completions: {
      create(request: {
        messages: Array<{ role: 'system' | 'user' | 'assistant'; content: string }>;
        stream: true;
        temperature?: number;
        max_tokens?: number;
      }): Promise<AsyncIterable<WebLlmChunk>>;
    };
  };
  unload?(): Promise<void>;
}

export interface WebLlmModuleLike {
  CreateMLCEngine(
    modelId: string,
    config?: {
      initProgressCallback?: (report: { progress: number; text: string }) => void;
    },
  ): Promise<WebLlmEngineLike>;
  prebuiltAppConfig?: {
    model_list?: Array<{ model_id: string; overrides?: { context_window_size?: number } }>;
  };
}

export interface WebGpuProviderOptions {
  hasWebGpu?: () => boolean;
  loadWebLlm?: () => Promise<WebLlmModuleLike>;
  now?: () => number;
  initialModelId?: string;
}

function defaultHasWebGpu(): boolean {
  return typeof navigator !== 'undefined' && 'gpu' in navigator && Boolean((navigator as { gpu?: unknown }).gpu);
}

async function defaultLoadWebLlm(): Promise<WebLlmModuleLike> {
  return (await import('@mlc-ai/web-llm')) as unknown as WebLlmModuleLike;
}

export function createWebGpuProvider(options: WebGpuProviderOptions = {}): DialogueModelProvider {
  const hasWebGpu = options.hasWebGpu ?? defaultHasWebGpu;
  const loadWebLlm = options.loadWebLlm ?? defaultLoadWebLlm;
  const now = options.now ?? (() => performance.now());

  let selectedId = options.initialModelId ?? WEBGPU_GEMMA_MODELS[0]!.id;
  let loadedModelId: string | null = null;
  let engine: WebLlmEngineLike | null = null;
  let activeContextWindow = WEBGPU_GEMMA_MODELS.find((m) => m.id === selectedId)?.contextWindow ?? 4096;

  return {
    id: 'webgpu',
    name: 'WebGPU Gemma (WebLLM)',
    kind: 'device',
    requiresExplicitLoad: true,
    modelOptions: WEBGPU_GEMMA_MODELS,

    selectedModel(): string {
      return selectedId;
    },

    selectModel(modelId: string): void {
      if (modelId === selectedId) return;
      selectedId = modelId;
      activeContextWindow = WEBGPU_GEMMA_MODELS.find((m) => m.id === modelId)?.contextWindow ?? 4096;
      if (loadedModelId !== modelId) {
        void engine?.unload?.();
        engine = null;
        loadedModelId = null;
      }
    },

    async checkAvailability(): Promise<ProviderAvailability> {
      if (!hasWebGpu()) {
        return { state: 'unavailable', label: 'not available (no WebGPU)' };
      }
      if (engine && loadedModelId === selectedId) {
        return {
          state: 'available',
          label: `ready (${loadedModelId})`,
          contextWindow: activeContextWindow,
        };
      }
      return {
        state: 'not-loaded',
        label: 'not loaded (click Load)',
        contextWindow: activeContextWindow,
      };
    },

    async load(onProgress?: (progress: LoadProgress) => void): Promise<ProviderAvailability> {
      if (!hasWebGpu()) {
        return { state: 'unavailable', label: 'not available (no WebGPU)' };
      }
      const targetModel = selectedId;
      onProgress?.({ progress: 0, text: `Loading WebLLM runtime for ${targetModel}...` });
      const webllm = await loadWebLlm();
      const prebuilt = webllm.prebuiltAppConfig?.model_list?.find((m) => m.model_id === targetModel);
      if (prebuilt?.overrides?.context_window_size) {
        activeContextWindow = prebuilt.overrides.context_window_size;
      }
      if (engine) {
        await engine.unload?.();
        engine = null;
        loadedModelId = null;
      }
      engine = await webllm.CreateMLCEngine(targetModel, {
        initProgressCallback(report) {
          onProgress?.({
            progress: Math.min(1, Math.max(0, report.progress)),
            text: report.text,
          });
        },
      });
      loadedModelId = targetModel;
      return {
        state: 'available',
        label: `ready (${loadedModelId})`,
        contextWindow: activeContextWindow,
      };
    },

    async generate(input: ProviderGenerateInput): Promise<ProviderGenerateResult> {
      if (!engine || loadedModelId !== selectedId) {
        throw new Error('WebGPU model is not loaded yet — click Load first');
      }
      if (input.estimatedTokens > activeContextWindow) {
        throw new ContextWindowExceededError(input.estimatedTokens, activeContextWindow);
      }
      const start = now();
      let rawText = '';
      let ttftMs: number | null = null;
      const stream = await engine.chat.completions.create({
        messages: input.messages.map((m) => ({ role: m.role, content: m.content })),
        stream: true,
        temperature: 0.7,
        max_tokens: 512,
      });
      for await (const chunk of stream) {
        if (input.signal?.aborted) break;
        const delta = chunk.choices?.[0]?.delta?.content ?? '';
        if (!delta) continue;
        if (ttftMs === null) ttftMs = Math.max(0, Math.round(now() - start));
        rawText += delta;
        input.onChunk?.(rawText);
      }
      const totalMs = Math.max(0, Math.round(now() - start));
      return {
        rawText,
        ttftMs,
        totalMs,
        contextWindow: activeContextWindow,
      };
    },
  };
}
