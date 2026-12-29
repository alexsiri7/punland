import { isSaveGame, type SaveGame } from '../domain/save';
import { apiBase } from './api';
import { SAVE_KEY } from './save';
import { safeLocalStorage } from './storage';

// The game from before sign-in (accounts spec, "Bringing a game from before sign-in"). Then the
// player was an anonymous id made up in this browser (kept under PLAYER_KEY) with the save in
// this browser under SAVE_KEY. Now the player is the signed-in Google account; on a first sign-in
// the game offers to bring a readable save still in this browser into the account (PUT /saves).
export const PLAYER_KEY = 'punland.player.v1';
/** Accounts that said no to bringing the old game in, so they aren't asked again. */
export const DECLINED_KEY = 'punland.import.declined.v1';

/** The game this browser played before sign-in, or null when there is none or it can't be read. */
export function legacyGame(storage: Storage | null = safeLocalStorage()): SaveGame | null {
  try {
    return readSave(storage?.getItem(SAVE_KEY) ?? null);
  } catch {
    return null;
  }
}

function readSave(raw: string | null): SaveGame | null {
  if (!raw) return null;
  try {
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

/**
 * Brings the old game into the signed-in account with `PUT /saves`. The old keys go once it is
 * in; on a failure they stay, so nothing is lost.
 */
export async function importLegacy(
  save: SaveGame,
  headers: Record<string, string>,
  options: Partial<ImportOptions> = {},
): Promise<boolean> {
  const base = options.base ?? apiBase();
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const storage = options.storage === undefined ? safeLocalStorage() : options.storage;
  try {
    const res = await fetch(`${base}/saves`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(save),
    });
    if (res.status !== 204) return false;
    forgetLegacy(storage);
    return true;
  } catch {
    return false;
  }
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
