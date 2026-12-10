import type { DevStore } from '../presentation/ui';
import { safeLocalStorage } from '../services/storage';

/** Where dev mode's on or off is kept in the browser. */
export const DEV_MODE_KEY = 'punland.devMode';

/**
 * Dev mode's store (scenes spec, "Dev mode"): on the dev site, in the dev Android app, and in
 * local and CI builds (`__DRAFTS__`, vite.config.ts), kept in the browser's storage; none on the
 * production site or in the production app build, which have no dev mode.
 */
export function devStore(drafts: boolean = __DRAFTS__, storage: Storage | null = safeLocalStorage()): DevStore | undefined {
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
  };
}
