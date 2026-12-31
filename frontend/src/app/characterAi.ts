import type { CharacterAiOption, CharacterAiStore, DialogueBackend } from '../presentation/ui';
import { AiLabApi } from '../services/aiLabApi';
import type { DialogueModelProvider, ProviderId } from '../services/aiProvider';
import {
  DEVICE_TURN_TIMEOUT_MS,
  DeviceDialogue,
  PROVIDER_LABELS,
  PROVIDER_ORDER,
  availabilityReason,
  isProviderId,
} from '../services/deviceDialogue';
import type { BackendDialogue } from '../services/dialogue';
import { createAndroidProvider } from '../services/providerAndroid';
import { createChromeProvider } from '../services/providerChrome';
import { createServerProvider } from '../services/providerServer';
import { createWebGpuProvider } from '../services/providerWebGpu';
import { safeLocalStorage } from '../services/storage';

/** Where the Settings menu's Character AI choice is kept in the browser (issue #702). */
export const CHARACTER_AI_KEY = 'punland.characterAi';

/** The Character AI choice of no AI at all: the characters say their written chats (app/writtenChats.ts). */
export const OFFLINE_CHATS = 'offline';
export type CharacterAiChoice = ProviderId | typeof OFFLINE_CHATS;

/** How the Settings menu names the server's AI and the written chats (Alex 2026-12-15: "AI chat" and "Offline"). */
export const AI_CHAT_LABEL = 'AI chat';
export const OFFLINE_LABEL = 'Offline (written chats)';

export interface CharacterAi extends CharacterAiStore {
  selected(): CharacterAiChoice;
  select(id: string): void;
  /** Wraps a server `BackendDialogue` in a device-first, server-fallback `DeviceDialogue`. */
  wrap(
    server: BackendDialogue,
    options: { game: string | null; annie?: { project: string; token: string }; timeoutMs?: number },
  ): DialogueBackend;
}

export interface CharacterAiOptions {
  storage?: Storage | null;
  providers?: Partial<Record<ProviderId, DialogueModelProvider>>;
  api?: Pick<AiLabApi, 'prompt' | 'evaluate'>;
  timeoutMs?: number;
}

/** Which models this build offers: WebGPU Gemma (WebLLM's downloads, the dev site's CSP) only with dev tools; the Android one where it can run. */
export interface CharacterAiBuild {
  drafts: boolean;
  app: boolean;
}

export function defaultProviders(build: CharacterAiBuild): Partial<Record<ProviderId, DialogueModelProvider>> {
  return {
    server: createServerProvider(),
    chrome: createChromeProvider(),
    ...(build.drafts && { webgpu: createWebGpuProvider() }),
    ...((build.app || build.drafts) && { android: createAndroidProvider() }),
  };
}

/**
 * The Character AI setting (dialogue spec, "Character AI setting"; the Settings menu): which model
 * answers the characters, kept in the browser. Server unless the player picks a model on their
 * device (Chrome's built-in Gemini Nano; in the Android app, Gemini Nano through AICore; with dev
 * tools, WebGPU Gemma too), which then answers each turn with the server as its fallback.
 */
export function createCharacterAi(
  build: CharacterAiBuild = { drafts: __DRAFTS__, app: __APP__ },
  options: CharacterAiOptions = {},
): CharacterAi {
  const storage = options.storage === undefined ? safeLocalStorage() : options.storage;
  const providers: Partial<Record<ProviderId, DialogueModelProvider>> = options.providers ?? defaultProviders(build);
  const api = options.api ?? new AiLabApi();
  const defaultTimeout = options.timeoutMs ?? DEVICE_TURN_TIMEOUT_MS;

  /** A model this build offers: a choice kept from a build that offered more falls back to Server. */
  const offered = (id: unknown): id is CharacterAiChoice =>
    id === OFFLINE_CHATS || (isProviderId(id) && (id === 'server' || Boolean(providers[id])));

  const readSelected = (): CharacterAiChoice => {
    try {
      const raw = storage?.getItem(CHARACTER_AI_KEY);
      return offered(raw) ? raw : OFFLINE_CHATS;
    } catch {
      return OFFLINE_CHATS;
    }
  };

  let current: CharacterAiChoice = readSelected();

  const probeOptions = async (): Promise<readonly CharacterAiOption[]> => {
    const models = await Promise.all(
      PROVIDER_ORDER.filter(offered).map(async (id): Promise<CharacterAiOption> => {
        const label = PROVIDER_LABELS[id];
        if (id === 'server') {
          return { id, label: AI_CHAT_LABEL, available: true };
        }
        const provider = providers[id];
        if (!provider) {
          return { id, label, available: false, reason: 'unavailable' };
        }
        try {
          const avail = await provider.checkAvailability();
          const loadable = (avail.state === 'not-loaded' || avail.state === 'downloadable') && typeof provider.load === 'function';
          const available = avail.state === 'available' || loadable;
          const reason = availabilityReason(avail);
          return {
            id,
            label,
            available,
            ...(loadable && { loadable: true }),
            ...(reason && { reason }),
          };
        } catch (err) {
          return {
            id,
            label,
            available: false,
            reason: err instanceof Error ? err.message : String(err),
          };
        }
      }),
    );
    return [{ id: OFFLINE_CHATS, label: OFFLINE_LABEL, available: true }, ...models];
  };

  return {
    selected(): CharacterAiChoice {
      current = storage ? readSelected() : current;
      return current;
    },
    select(id: string): void {
      if (!offered(id)) return;
      current = id;
      try {
        if (id === OFFLINE_CHATS) storage?.removeItem(CHARACTER_AI_KEY);
        else storage?.setItem(CHARACTER_AI_KEY, id);
      } catch {
        // Storage full or refused: selection lasts for this visit only.
      }
    },
    options: probeOptions,
    async load(id: string, onProgress?: (text: string) => void): Promise<readonly CharacterAiOption[]> {
      if (isProviderId(id) && providers[id]?.load) {
        await providers[id]!.load!((progress) => {
          onProgress?.(progress.text || `Loading (${Math.round(progress.progress * 100)}%)`);
        });
      }
      return probeOptions();
    },
    wrap(server, wrapOptions): DialogueBackend {
      return new DeviceDialogue({
        game: wrapOptions.game,
        ...(wrapOptions.annie ? { annie: wrapOptions.annie } : {}),
        server,
        api,
        providers,
        // Offline turns never reach it (app/writtenChats.ts); its songs and news fall back to the server's.
        selected: () => {
          const choice = storage ? readSelected() : current;
          return choice === OFFLINE_CHATS ? 'server' : choice;
        },
        timeoutMs: wrapOptions.timeoutMs ?? defaultTimeout,
      });
    },
  };
}

