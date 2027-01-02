import { isSaveGame, type SaveGame } from '../domain/save';
import { apiBase } from './api';
import { SAVE_KEY } from './save';
import { safeLocalStorage } from './storage';

// The game from before sign-in (accounts spec, "Bringing a game from before sign-in"). Then the
// player was an anonymous id made up in this browser (kept under PLAYER_KEY and sent as
// X-Player-Id), with the save in this browser under SAVE_KEY and a copy behind the backend.
// Now the player is the signed-in Google account, and the backend keeps no game from before; on a
// first sign-in the game offers to save this browser's copy as the account's own (PUT /saves).
export const PLAYER_KEY = 'punland.player.v1';
/** Accounts that said no to bringing the old game in, so they aren't asked again. */
export const DECLINED_KEY = 'punland.import.declined.v1';

/** The game this browser played before sign-in, or null when it holds none that can be read. */
export function legacyGame(storage: Storage | null = safeLocalStorage()): SaveGame | null {
  try {
    const raw = storage?.getItem(SAVE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return isSaveGame(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

/** Whether this account already said no to bringing the old game in. */
export function declined(account: string, storage: Storage | null = safeLocalStorage()): boolean {
  try {
    return (storage?.getItem(DECLINED_KEY) ?? '').split(' ').includes(account);
  } catch {
    return false;
  }
}

export function decline(account: string, storage: Storage | null = safeLocalStorage()): void {
  try {
    const list = (storage?.getItem(DECLINED_KEY) ?? '').split(' ').filter(Boolean);
    storage?.setItem(DECLINED_KEY, [...list, account].join(' '));
  } catch {
    // ignore: they will be asked again
  }
}

export interface ImportOptions {
  base: string;
  fetch: typeof globalThis.fetch;
  storage: Storage | null;
}

/** Forgets the game this browser played before sign-in. */
export function forgetLegacy(storage: Storage | null = safeLocalStorage()): void {
  try {
    storage?.removeItem(PLAYER_KEY);
    storage?.removeItem(SAVE_KEY);
  } catch {
    // Blocked storage: there was nothing to read from it either.
  }
}

/**
 * Saves the old game as the signed-in account's. This browser forgets it only once the backend
 * says it is stored; otherwise it stays, and the answer is false.
 */
export async function importLegacy(
  save: SaveGame,
  headers: Record<string, string>,
  options: Partial<ImportOptions> = {},
): Promise<boolean> {
  const base = options.base ?? apiBase();
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  try {
    const res = await fetch(`${base}/saves`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(save),
    });
    if (res.status !== 204) return false;
  } catch {
    return false;
  }
  forgetLegacy(options.storage);
  return true;
}
