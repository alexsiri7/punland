// Saved-game storage behind a small interface, so the title screen only asks
// "is there a save?" and "load it", and the game only says "save this".
// The game autosaves through BackendSaveStore: a copy in this browser
// (LocalSaveStore, one per signed-in account) and one behind the backend, which
// keys it by the signed-in account (the session in ./auth.ts). Continue takes whichever copy is newer, so the game
// keeps saving and resuming while the backend is down.

import { apiBase } from './api';
import { isSaveGame, type SaveGame } from '../domain/save';
import { authHeaders } from './auth';
import { safeLocalStorage } from './storage';

export interface SaveStore {
  load(): Promise<SaveGame | null>;
  save(game: SaveGame): Promise<void>;
  clear(): Promise<void>;
}

/** The save as kept before sign-in existed; now only read, to offer it to the account (./auth.ts). */
export const SAVE_KEY = 'punland.save.v1';

/** `store`, stamping each save with the game it is made for. */
export function savesFor(game: string, store: SaveStore): SaveStore {
  return {
    load: () => store.load(),
    save: (saved) => store.save({ ...saved, gameId: game }),
    clear: () => store.clear(),
  };
}

/** Browser-local save. Unreadable or malformed data counts as "no save". */
export class LocalSaveStore implements SaveStore {
  constructor(
    private readonly storage: Storage | null = safeLocalStorage(),
    private readonly key: string = SAVE_KEY,
  ) {}

  async load(): Promise<SaveGame | null> {
    try {
      const raw = this.storage?.getItem(this.key);
      if (!raw) return null;
      const parsed: unknown = JSON.parse(raw);
      return isSaveGame(parsed) ? parsed : null;
    } catch {
      return null;
    }
  }

  async save(game: SaveGame): Promise<void> {
    try {
      this.storage?.setItem(this.key, JSON.stringify(game));
    } catch {
      // Storage full or blocked (private mode): the game keeps running unsaved.
    }
  }

  async clear(): Promise<void> {
    try {
      this.storage?.removeItem(this.key);
    } catch {
      // ignore
    }
  }
}

export interface BackendOptions {
  base: string;
  /** Who is saving: the session's Authorization header. */
  headers: () => Record<string, string>;
  fetch: typeof globalThis.fetch;
  /** How long Continue waits for the backend before going with the local copy. */
  timeoutMs: number;
}

/**
 * The local copy plus the backend's (GET/PUT/DELETE /saves). The local copy is written first
 * and the backend's in the background, in call order; a backend that is down, slow or refuses
 * never fails a save or a load, it only leaves the local copy to go on.
 */
export class BackendSaveStore implements SaveStore {
  private readonly options: BackendOptions;
  private writes: Promise<void> = Promise.resolve();

  constructor(
    private readonly local: SaveStore,
    options: Partial<BackendOptions> = {},
  ) {
    this.options = {
      base: options.base ?? apiBase(),
      headers: options.headers ?? (() => authHeaders()),
      fetch: options.fetch ?? globalThis.fetch.bind(globalThis),
      timeoutMs: options.timeoutMs ?? 3000,
    };
  }

  async load(): Promise<SaveGame | null> {
    const [local, remote] = await Promise.all([this.local.load(), this.remote()]);
    if (!local || !remote) return local ?? remote;
    return Date.parse(remote.savedAt) > Date.parse(local.savedAt) ? remote : local;
  }

  save(game: SaveGame): Promise<void> {
    const local = this.local.save(game);
    const remote = this.send('PUT', JSON.stringify(game));
    return Promise.all([local, remote]).then(() => undefined);
  }

  async clear(): Promise<void> {
    await this.local.clear();
    void this.send('DELETE');
  }

  private async remote(): Promise<SaveGame | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}/saves`, {
        headers: this.options.headers(),
        signal: AbortSignal.timeout(this.options.timeoutMs),
      });
      if (res.status !== 200) return null;
      const game: unknown = await res.json();
      return isSaveGame(game) ? game : null;
    } catch {
      return null;
    }
  }

  /** Queues a write so the backend sees them in the order the game made them. */
  private send(method: 'PUT' | 'DELETE', body?: string): Promise<void> {
    const headers: Record<string, string> = { ...this.options.headers() };
    const init: RequestInit = { method, headers };
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = body;
    }
    const write = async () => {
      await this.options.fetch(`${this.options.base}/saves`, init);
    };
    this.writes = this.writes.then(write).catch(() => undefined);
    return this.writes;
  }
}
