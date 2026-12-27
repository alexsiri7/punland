import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { isSaveFor, isSaveGame, type SaveGame } from '../../src/domain';
import { accountSaves, BackendSaveStore, LocalSaveStore, PUT_GAP_MS, RETRY_MS, RETRY_TRIES, SAVE_KEY, savesFor } from '../../src/services/save';
import { accountSaveKey, forgetAccount, SESSION_KEY, signOut } from '../../src/services/auth';

const game: SaveGame = { version: 1, room: 'opening', savedAt: '2026-10-24T12:00:00.000Z' };

describe('LocalSaveStore', () => {
  beforeEach(() => localStorage.clear());

  it('has no save in a fresh browser', async () => {
    expect(await new LocalSaveStore().load()).toBeNull();
  });

  it('round-trips a save', async () => {
    const store = new LocalSaveStore();
    await store.save(game);
    expect(await store.load()).toEqual(game);
  });

  it('treats malformed data as no save', async () => {
    localStorage.setItem(SAVE_KEY, '{not json');
    expect(await new LocalSaveStore().load()).toBeNull();
    localStorage.setItem(SAVE_KEY, JSON.stringify({ version: 99 }));
    expect(await new LocalSaveStore().load()).toBeNull();
  });

  it('clears the save', async () => {
    const store = new LocalSaveStore();
    await store.save(game);
    await store.clear();
    expect(await store.load()).toBeNull();
  });

  it('works without storage (blocked localStorage)', async () => {
    const store = new LocalSaveStore(null);
    await store.save(game);
    expect(await store.load()).toBeNull();
  });
});

describe('BackendSaveStore', () => {
  beforeEach(() => localStorage.clear());

  const older: SaveGame = { version: 1, room: 'opening', savedAt: '2026-10-24T12:00:00.000Z' };
  const newer: SaveGame = { version: 1, room: 'pub', savedAt: '2026-10-25T12:00:00.000Z' };
  const PLAYER = 'b5f1c0de-0000-4000-8000-000000000000';

  interface Call {
    method: string;
    headers: Record<string, string>;
    body?: string | undefined;
  }

  /** A backend that answers GET with `answer` and records every request. */
  function backend(answer: () => Promise<Response>) {
    const calls: Call[] = [];
    const fetch = async (_url: RequestInfo | URL, init: RequestInit = {}) => {
      const method = init.method ?? 'GET';
      calls.push({ method, headers: init.headers as Record<string, string>, body: init.body as string | undefined });
      return method === 'GET' ? answer() : new Response(null, { status: 204 });
    };
    return { calls, fetch: fetch as typeof globalThis.fetch };
  }

  const json = (body: unknown) => async () => Response.json(body);
  const noSave = async () => new Response(null, { status: 204 });
  const store = (local: SaveGame | null, answer: () => Promise<Response>) => {
    if (local) localStorage.setItem(SAVE_KEY, JSON.stringify(local));
    const fake = backend(answer);
    return { ...fake, store: new BackendSaveStore(new LocalSaveStore(), { base: 'https://api', headers: () => ({ Authorization: `Bearer ${PLAYER}` }), fetch: fake.fetch }) };
  };

  it('continues from the backend copy when it is newer', async () => {
    expect(await store(older, json(newer)).store.load()).toEqual(newer);
  });

  it('continues from the local copy when it is newer', async () => {
    expect(await store(newer, json(older)).store.load()).toEqual(newer);
  });

  it('continues from the backend copy in a browser without one', async () => {
    expect(await store(null, json(newer)).store.load()).toEqual(newer);
  });

  it('goes with the local copy when the backend has none, is down or answers nonsense', async () => {
    expect(await store(older, noSave).store.load()).toEqual(older);
    expect(await store(older, () => Promise.reject(new TypeError('offline'))).store.load()).toEqual(older);
    expect(await store(older, json({ status: 'ok' })).store.load()).toEqual(older);
    localStorage.clear();
    expect(await store(null, noSave).store.load()).toBeNull();
  });

  it('does not write this browser\'s copy when loading', async () => {
    const { store: s } = store(older, json(newer));
    await s.load();
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!)).toEqual(older);
  });

  it('saves locally at once and PUTs the save for this player', async () => {
    const { store: s, calls } = store(null, noSave);
    const saved = s.save(newer);
    expect(JSON.parse(localStorage.getItem(SAVE_KEY)!)).toEqual(newer);
    await saved;
    expect(calls).toEqual([
      { method: 'PUT', headers: { Authorization: `Bearer ${PLAYER}`, 'Content-Type': 'application/json' }, body: JSON.stringify(newer) },
    ]);
  });

  it('sends writes in the order the game made them', async () => {
    const { store: s, calls } = store(older, noSave);
    await s.clear();
    await s.save(newer);
    expect(calls.map((c) => c.method)).toEqual(['DELETE', 'PUT']);
    expect(localStorage.getItem(SAVE_KEY)).toBe(JSON.stringify(newer));
  });

  describe('in a fast cutscene, which saves on every goal and flag', () => {
    beforeEach(() => vi.useFakeTimers());
    afterEach(() => vi.useRealTimers());

    /** A store whose backend answers each PUT with `status` (and its Retry-After), recording the bodies PUT. */
    const timed = (answer: () => Response = () => new Response(null, { status: 204 })) => {
      const puts: string[] = [];
      const fetch = (async (_url: RequestInfo | URL, init: RequestInit = {}) => {
        puts.push(init.body as string);
        return answer();
      }) as typeof globalThis.fetch;
      const s = new BackendSaveStore(new LocalSaveStore(), { base: 'https://api', headers: () => ({}), fetch, now: () => Date.now(), random: () => 0, page: null });
      return { s, puts };
    };
    const at = (room: string): SaveGame => ({ version: 1, room, savedAt: '2026-12-04T12:00:00.000Z' });

    it('keeps every save locally at once, and PUTs the latest of a burst once the gap is up', async () => {
      const { s, puts } = timed();
      void s.save(at('one'));
      await vi.advanceTimersByTimeAsync(0);
      for (const room of ['two', 'three', 'four', 'five']) {
        void s.save(at(room));
        expect(JSON.parse(localStorage.getItem(SAVE_KEY)!).room).toBe(room);
      }
      expect(puts.map((b) => JSON.parse(b).room)).toEqual(['one']);
      await vi.advanceTimersByTimeAsync(PUT_GAP_MS);
      expect(puts.map((b) => JSON.parse(b).room)).toEqual(['one', 'five']);
      await vi.advanceTimersByTimeAsync(10 * PUT_GAP_MS);
      expect(puts).toHaveLength(2);
    });

    it("holds the save back for the backend's Retry-After when it had too many, then sends the latest", async () => {
      let busy = true;
      const { s, puts } = timed(() =>
        busy ? new Response(null, { status: 429, headers: { 'Retry-After': '20' } }) : new Response(null, { status: 204 }),
      );
      await vi.advanceTimersByTimeAsync(0);
      const saved = s.save(at('one'));
      await vi.advanceTimersByTimeAsync(0);
      // The save is not held up by the backend: the local copy is all the game waits for.
      await expect(saved).resolves.toBeUndefined();
      busy = false;
      void s.save(at('two'));
      await vi.advanceTimersByTimeAsync(19_000);
      expect(puts).toHaveLength(1);
      await vi.advanceTimersByTimeAsync(1_000);
      expect(puts.map((b) => JSON.parse(b).room)).toEqual(['one', 'two']);
    });

    it('backs off longer each time the backend fails or is out of reach, never retrying in a loop, then waits for the next save', async () => {
      // The backend down (503) for a long while: the save is tried again after RETRY_MS, then
      // twice that, and so on (jitter at its least here), and given up after RETRY_TRIES.
      const { s, puts } = timed(() => new Response(null, { status: 503 }));
      await vi.advanceTimersByTimeAsync(0);
      void s.save(at('one'));
      await vi.advanceTimersByTimeAsync(0);
      expect(puts).toHaveLength(1);
      let waited = 0;
      for (let n = 1; n < RETRY_TRIES; n++) {
        const wait = (RETRY_MS * 2 ** (n - 1)) / 2;
        await vi.advanceTimersByTimeAsync(wait - 1);
        expect(puts).toHaveLength(n);
        await vi.advanceTimersByTimeAsync(1);
        expect(puts).toHaveLength(n + 1);
        waited += wait;
      }
      // Given up: nothing more until the game saves again.
      await vi.advanceTimersByTimeAsync(60 * 60_000);
      expect(puts).toHaveLength(RETRY_TRIES);
      expect(waited).toBeGreaterThan(60_000);
    });

    it('retries a save that never reached the backend (offline) the same way, and goes back to normal once one gets through', async () => {
      let down = true;
      const puts: string[] = [];
      const fetch = (async (_url: RequestInfo | URL, init: RequestInit = {}) => {
        puts.push(init.body as string);
        if (down) throw new TypeError('offline');
        return new Response(null, { status: 204 });
      }) as typeof globalThis.fetch;
      const s = new BackendSaveStore(new LocalSaveStore(), { base: 'https://api', headers: () => ({}), fetch, now: () => Date.now(), random: () => 0.999, page: null });
      await vi.advanceTimersByTimeAsync(0);
      void s.save(at('one'));
      await vi.advanceTimersByTimeAsync(0);
      expect(puts).toHaveLength(1);
      // With the jitter at its most, the first retry waits nearly RETRY_MS.
      await vi.advanceTimersByTimeAsync(RETRY_MS * 0.99);
      expect(puts).toHaveLength(1);
      down = false;
      await vi.advanceTimersByTimeAsync(RETRY_MS * 0.02);
      expect(puts).toHaveLength(2);
      void s.save(at('two'));
      await vi.advanceTimersByTimeAsync(PUT_GAP_MS);
      expect(puts.map((b) => JSON.parse(b).room)).toEqual(['one', 'one', 'two']);
    });
  });

  it('does not fail a save when the backend is down', async () => {
    const s = new BackendSaveStore(new LocalSaveStore(), {
      base: 'https://api',
      headers: () => ({ Authorization: `Bearer ${PLAYER}` }),
      fetch: () => Promise.reject(new TypeError('offline')),
    });
    await expect(s.save(newer)).resolves.toBeUndefined();
    expect(await s.load()).toEqual(newer);
  });
});

describe('saves belong to a game', () => {
  beforeEach(() => localStorage.clear());

  it('reads a save only when its game is a name', () => {
    expect(isSaveGame({ ...game, gameId: 'tune-story' })).toBe(true);
    expect(isSaveGame({ ...game, gameId: 7 })).toBe(false);
  });

  it('belongs to the game it names, and a save naming none to the game being played', () => {
    expect(isSaveFor(game, 'tune-story')).toBe(true);
    expect(isSaveFor({ ...game, gameId: 'tune-story' }, 'tune-story')).toBe(true);
    expect(isSaveFor({ ...game, gameId: 'another-game' }, 'tune-story')).toBe(false);
  });

  it('stamps every save with the game it is made for', async () => {
    const local = new LocalSaveStore();
    await savesFor('lighthouse', local).save(game);
    expect(await local.load()).toEqual({ ...game, gameId: 'lighthouse' });
  });
});

// Accounts spec, "Deleting your data", scenario "A game still open in another tab".
describe("an account's saves", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.useFakeTimers();
  });
  afterEach(() => vi.useRealTimers());

  const signIn = (account: string, expires_at = 4_102_444_800) =>
    localStorage.setItem(SESSION_KEY, JSON.stringify({ token: `${account}-token`, expires_at, name: account, email: `${account}@example.com`, site: 'prod', account }));

  /** `me`'s open game, built once as a page does: `save` saves it, and answers what each PUT so far was authorized by. */
  function openGame() {
    const puts: (string | null)[] = [];
    const store = accountSaves('me', {
      base: 'https://api',
      page: null,
      fetch: async (_url, init) => {
        puts.push(new Headers(init?.headers).get('Authorization'));
        return new Response(null, { status: 204 });
      },
    });
    const save = async () => {
      void store.save(game);
      await vi.runAllTimersAsync();
      return puts;
    };
    return { store, save };
  }

  const kept = () => localStorage.getItem(accountSaveKey('me'));

  it('are kept here and behind the backend while they are signed in', async () => {
    signIn('me');
    expect(await openGame().save()).toEqual(['Bearer me-token']);
    expect(kept()).not.toBeNull();
  });

  it('are still kept here once the session has expired', async () => {
    signIn('me', 0);
    await openGame().save();
    expect(kept()).not.toBeNull();
  });

  it('are still kept by an open game after signing out and in again', async () => {
    signIn('me');
    const open = openGame();
    signOut();
    signIn('me');
    expect(await open.save()).toEqual(['Bearer me-token']);
    expect(kept()).not.toBeNull();
  });

  it.each([
    ['nobody is signed in', () => signOut()],
    ['someone else is signed in', () => signIn('other')],
    ['their data is deleted', () => forgetAccount('me')],
    ['their data is deleted and they sign in again', () => (forgetAccount('me'), signIn('me'))],
    ['their data is deleted while someone else is signed in, and they sign in again', () => (signIn('other'), forgetAccount('me'), signIn('me'))],
  ])('are not brought back by a game still open when %s', async (_, then) => {
    signIn('me');
    const open = openGame();
    await open.save();
    then();
    localStorage.removeItem(accountSaveKey('me'));
    expect(await open.save()).toEqual(['Bearer me-token', null]);
    expect(kept()).toBeNull();
    expect(localStorage.getItem(accountSaveKey('other'))).toBeNull();
  });

  it('that a later game keeps are not cleared by one open since before a deletion', async () => {
    signIn('me');
    const before = openGame();
    forgetAccount('me');
    signIn('me');
    await openGame().save();
    await before.store.clear();
    expect(kept()).not.toBeNull();
  });
});
