import type { DevStore } from '../presentation/ui';
import { safeLocalStorage } from '../services/storage';

/** Where dev mode's on or off is kept in the browser. */
export const DEV_MODE_KEY = 'punland.devMode';
/** Where the dev column's open tab and act filter are kept. */
export const DEV_TAB_KEY = 'punland.devTab';
export const DEV_ACT_KEY = 'punland.devAct';

/**
 * Dev mode's store (scenes spec, "Dev mode"): on the dev site, in the dev Android app, and in
 * local and CI builds (`__DRAFTS__`, vite.config.ts), kept in the browser's storage; none on the
 * production site or in the production app build, which have no dev mode.
 */
export function devStore(drafts: boolean = __DRAFTS__, storage: Storage | null = safeLocalStorage()): DevStore | undefined {
  if (!drafts) return undefined;
  const keep = (key: string, value: string | null) => {
    try {
      if (value === null) storage?.removeItem(key);
      else storage?.setItem(key, value);
    } catch {
      // Storage full or refused: it lasts for this visit only.
    }
  };
  return {
    on: () => storage?.getItem(DEV_MODE_KEY) === 'on',
    set: (on) => keep(DEV_MODE_KEY, on ? 'on' : null),
    tab: () => storage?.getItem(DEV_TAB_KEY) ?? null,
    setTab: (name) => keep(DEV_TAB_KEY, name),
    act: () => storage?.getItem(DEV_ACT_KEY) ?? null,
    setAct: (act) => keep(DEV_ACT_KEY, act),
  };
}
