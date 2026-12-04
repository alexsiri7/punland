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
  /** The clock, in ms (Date.now): how long since the last PUT. */
  now: () => number;
  /** Where the page says it is being left (`pagehide`), to send the save waiting then; none in tests. */
  page: Pick<Window, 'addEventListener'> | null;
}

/**
 * The least time between two PUTs of the save, in ms. The backend takes a burst of saves, then
 * 20 a minute for an account (backend config.py): one every 3 s. A cutscene that reaches a goal
 * and sets flags line after line saves each time, so the saves in between are coalesced: the
 * local copy has every one at once, and the backend gets the latest when its turn comes.
 */
export const PUT_GAP_MS = 3000;
/** How long to hold the save back after the backend says it had too many, without a Retry-After. */
export const RETRY_MS = 10_000;

/**
 * The local copy plus the backend's (GET/PUT/DELETE /saves). The local copy is written first,
 * and the backend's in the background, in call order, at most one PUT every PUT_GAP_MS: saves
 * made meanwhile are coalesced into one PUT of the latest. A 429 holds the save back for its
 * Retry-After, then sends the latest. The save still waiting when the page is left goes then.
 * A backend that is down, slow or refuses never fails a save or a load, it only leaves the local
 * copy to go on.
 */
export class BackendSaveStore implements SaveStore {
  private readonly options: BackendOptions;
  private writes: Promise<unknown> = Promise.resolve();
  /** The latest save not yet PUT, and the saves waiting on it. */
  private pending: { body: string; done: (() => void)[] } | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  private putting = false;
  /** When the last PUT went, and the earliest the next may (after a 429). */
  private lastPut = -Infinity;
  private notBefore = -Infinity;

  constructor(
    private readonly local: SaveStore,
    options: Partial<BackendOptions> = {},
  ) {
    this.options = {
      base: options.base ?? apiBase(),
      headers: options.headers ?? (() => authHeaders()),
      fetch: options.fetch ?? globalThis.fetch.bind(globalThis),
      timeoutMs: options.timeoutMs ?? 3000,
      now: options.now ?? Date.now,
      page: options.page !== undefined ? options.page : typeof window === 'undefined' ? null : window,
    };
    // Leaving the page (closing the tab, or a phone putting it away): the waiting save goes now.
    this.options.page?.addEventListener('pagehide', () => void this.flush(true));
  }

  async load(): Promise<SaveGame | null> {
    const [local, remote] = await Promise.all([this.local.load(), this.remote()]);
    if (!local || !remote) return local ?? remote;
    return Date.parse(remote.savedAt) > Date.parse(local.savedAt) ? remote : local;
  }

  save(game: SaveGame): Promise<void> {
    const local = this.local.save(game);
    const remote = new Promise<void>((resolve) => {
      const done = this.pending?.done ?? [];
      done.push(resolve);
      this.pending = { body: JSON.stringify(game), done };
      this.schedule();
    });
    return Promise.all([local, remote]).then(() => undefined);
  }

  async clear(): Promise<void> {
    await this.local.clear();
    // A save still waiting would bring back what is cleared.
    clearTimeout(this.timer);
    this.timer = undefined;
    for (const done of this.pending?.done ?? []) done();
    this.pending = null;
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

  /** Sends the waiting save when its turn comes: PUT_GAP_MS after the last PUT, and not before a 429's wait. */
  private schedule(): void {
    if (this.timer !== undefined || this.putting || !this.pending) return;
    const now = this.options.now();
    const wait = Math.max(0, this.lastPut + PUT_GAP_MS - now, this.notBefore - now);
    this.timer = setTimeout(() => {
      this.timer = undefined;
      void this.flush(false);
    }, wait);
  }

  /** PUTs the latest waiting save; `leaving`: now, whatever the gap, kept alive as the page goes. */
  private async flush(leaving: boolean): Promise<void> {
    const sending = this.pending;
    if (!sending || (this.putting && !leaving)) return;
    if (leaving) {
      clearTimeout(this.timer);
      this.timer = undefined;
    }
    this.pending = null;
    this.putting = true;
    this.lastPut = this.options.now();
    const res = await this.send('PUT', sending.body, leaving);
    this.putting = false;
    if (res?.status === 429 && !this.pending) {
      // Too many: the same save again once the backend says, unless a newer one comes first.
      const after = Number(res.headers.get('Retry-After'));
      this.notBefore = this.options.now() + (Number.isFinite(after) && after > 0 ? after * 1000 : RETRY_MS);
      this.pending = { body: sending.body, done: [] };
    }
    for (const done of sending.done) done();
    this.schedule();
  }

  /** Queues a write so the backend sees them in the order the game made them; its response, or null. */
  private send(method: 'PUT' | 'DELETE', body?: string, keepalive = false): Promise<Response | null> {
    const headers: Record<string, string> = { ...this.options.headers() };
    const init: RequestInit = { method, headers };
    if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = body;
    }
    if (keepalive) init.keepalive = true;
    const write = this.writes.then(() => this.options.fetch(`${this.options.base}/saves`, init)).catch(() => null);
    this.writes = write;
    return write;
  }
}
