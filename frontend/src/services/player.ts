import { isSaveGame, type SaveGame } from '../domain/save';
import { apiBase } from './api';
import { SAVE_KEY } from './save';
import { safeLocalStorage } from './storage';

// The game from before sign-in (accounts spec, "Bringing a game from before sign-in"). Then the
// player was an anonymous id made up in this browser (kept under PLAYER_KEY and sent as
// X-Player-Id), with the save in this browser under SAVE_KEY and a copy behind the backend.
// Now the player is the signed-in Google account; on a first sign-in the game offers to bring
// that old game, and the characters' memories of it, into the account (POST /saves/import).
export const PLAYER_KEY = 'punland.player.v1';
/** Accounts that said no to bringing the old game in, so they aren't asked again. */
export const DECLINED_KEY = 'punland.import.declined.v1';

const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export interface LegacyGame {
  /** The old anonymous id, when this browser has one. */
  player: string | null;
  /** The old save in this browser, when it has one that can be read. */
  save: SaveGame | null;
}

/** The game this browser played before sign-in, or null when there is none. */
export function legacyGame(storage: Storage | null = safeLocalStorage()): LegacyGame | null {
  try {
    const id = storage?.getItem(PLAYER_KEY) ?? null;
    const save = readSave(storage?.getItem(SAVE_KEY) ?? null);
    const player = id !== null && UUID4.test(id) ? id : null;
    return player || save ? { player, save } : null;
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
 * Brings the old game into the signed-in account: the save (this browser's copy, or the backend's
 * when this browser lost it) and the characters' memories. The old keys go once it is in; on a
 * failure they stay, so nothing is lost. Answers the save now in the account, or null if it failed.
 */
export async function importLegacy(
  legacy: LegacyGame,
  headers: Record<string, string>,
  options: Partial<ImportOptions> = {},
): Promise<SaveGame | 'nothing' | null> {
  const base = options.base ?? apiBase();
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const storage = options.storage === undefined ? safeLocalStorage() : options.storage;
  const body = {
    player: legacy.player ?? crypto.randomUUID(),
    ...(legacy.save ? { game: legacy.save } : {}),
  };
  try {
    const res = await fetch(`${base}/saves/import`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...headers },
      body: JSON.stringify(body),
    });
    if (res.status !== 204 && res.status !== 404) return null;
    let save: SaveGame | 'nothing' = legacy.save ?? 'nothing';
    if (res.status === 204 && !legacy.save) {
      const got = await fetch(`${base}/saves`, { headers });
      const game: unknown = got.status === 200 ? await got.json() : null;
      save = isSaveGame(game) ? game : 'nothing';
    }
    try {
      storage?.removeItem(PLAYER_KEY);
      storage?.removeItem(SAVE_KEY);
    } catch {
      // ignore
    }
    return save;
  } catch {
    return null;
  }
}
