import type { CharacterAiOption, CharacterAiStore, DevStore, DialogueBackend } from '../presentation/ui';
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

/** Where dev mode's on or off is kept in the browser. */
export const DEV_MODE_KEY = 'punland.devMode';

/** Where the dev-mode Character AI selection is kept in the browser (issue #702). */
export const CHARACTER_AI_KEY = 'punland.dev.characterAi';

export interface DevCharacterAi extends CharacterAiStore {
  selected(): ProviderId;
  select(id: string): void;
  /** Wraps a server `BackendDialogue` in a device-first, server-fallback `DeviceDialogue`. */
  wrap(
    server: BackendDialogue,
    options: { game: string | null; annie?: { project: string; token: string }; timeoutMs?: number },
  ): DialogueBackend;
}

export interface DevCharacterAiOptions {
  storage?: Storage | null;
  providers?: Partial<Record<ProviderId, DialogueModelProvider>>;
  api?: Pick<AiLabApi, 'prompt' | 'evaluate'>;
  timeoutMs?: number;
}

/**
 * Dev-only Character AI controller (dialogue spec, "Dev-only character AI toggle", issue #702).
 *
 * Returns `undefined` when `drafts` (`__DRAFTS__`) is false so production web and production app
 * builds never instantiate device providers or read the dev setting.
 */
export function createDevCharacterAi(
  drafts: boolean = __DRAFTS__,
  options: DevCharacterAiOptions = {},
): DevCharacterAi | undefined {
  if (!drafts) return undefined;
  const storage = options.storage === undefined ? safeLocalStorage() : options.storage;
  const providers: Partial<Record<ProviderId, DialogueModelProvider>> = options.providers ?? {
    server: createServerProvider(),
    chrome: createChromeProvider(),
    webgpu: createWebGpuProvider(),
    android: createAndroidProvider(),
  };
  const api = options.api ?? new AiLabApi();
  const defaultTimeout = options.timeoutMs ?? DEVICE_TURN_TIMEOUT_MS;

  const readSelected = (): ProviderId => {
    try {
      const raw = storage?.getItem(CHARACTER_AI_KEY);
      return isProviderId(raw) ? raw : 'server';
    } catch {
      return 'server';
    }
  };

  let current: ProviderId = readSelected();

  const probeOptions = async (): Promise<readonly CharacterAiOption[]> => {
    return Promise.all(
      PROVIDER_ORDER.map(async (id): Promise<CharacterAiOption> => {
        const label = PROVIDER_LABELS[id];
        if (id === 'server') {
          return { id, label, available: true };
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
  };

  return {
    selected(): ProviderId {
      current = storage ? readSelected() : current;
      return current;
    },
    select(id: string): void {
      if (!isProviderId(id)) return;
      current = id;
      try {
        if (id === 'server') storage?.removeItem(CHARACTER_AI_KEY);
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
        selected: () => (storage ? readSelected() : current),
        timeoutMs: wrapOptions.timeoutMs ?? defaultTimeout,
      });
    },
  };
}

/**
 * Dev mode's store (scenes spec, "Dev mode"): on the dev site, in the dev Android app, and in
 * local and CI builds (`__DRAFTS__`, vite.config.ts), kept in the browser's storage; none on the
 * production site or in the production app build, which have no dev mode.
 */
export function devStore(
  drafts: boolean = __DRAFTS__,
  storage: Storage | null = safeLocalStorage(),
  ai?: CharacterAiStore,
): DevStore | undefined {
  if (!drafts) return undefined;
  return {
    on: () => storage?.getItem(DEV_MODE_KEY) === 'on',
    set: (on) => {
      try {
        if (on) storage?.setItem(DEV_MODE_KEY, 'on');
        else storage?.removeItem(DEV_MODE_KEY);
      } catch {
        // Storage full or refused: dev mode lasts for this visit only.
      }
    },
    ...(ai ? { ai } : {}),
  };
}
