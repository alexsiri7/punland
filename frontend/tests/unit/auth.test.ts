import { Capacitor } from '@capacitor/core';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  accountSaveKey,
  authConfig,
  authHeaders,
  clearNativeSignIn,
  completeSignIn,
  currentSession,
  GOOGLE_AUTH,
  googleClientId,
  isNativeAuth,
  PENDING_KEY,
  SESSION_KEY,
  signIn,
  signInNative,
  signOut,
  startSignIn,
  type NativeGoogleSignIn,
} from '../../src/services/auth';

// Accounts spec: Sign-in to play, Signing out, Dev site for collaborators.

const SESSION = { token: 'tok', expires_at: 2_000_000_000, name: 'Paws', email: 'cat@example.com', site: 'prod', account: 'acc' };
const NOW = () => 1_900_000_000_000;

function page(href: string) {
  const url = new URL(href);
  const assigned: string[] = [];
  const location = {
    origin: url.origin,
    pathname: url.pathname,
    search: url.search,
    hash: url.hash,
    assign: (to: string) => assigned.push(to),
  } as unknown as Location;
  const replaced: string[] = [];
  const history = { replaceState: (_s: unknown, _t: string, to: string) => replaced.push(to) } as unknown as History;
  return { location, history, assigned, replaced };
}

function backend(status: number, body: unknown) {
  const calls: { url: string; body: unknown }[] = [];
  const fetch = (async (url: string, init: RequestInit = {}) => {
    calls.push({ url, body: init.body ? JSON.parse(init.body as string) : null });
    return Response.json(body, { status });
  }) as unknown as typeof globalThis.fetch;
  return { calls, fetch };
}

describe('sign-in', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('is not set up while the backend has no client id', async () => {
    expect(await googleClientId({ base: '', fetch: backend(200, { google_client_id: null }).fetch })).toBeNull();
    expect(await authConfig({ base: '', fetch: backend(200, { google_client_id: null, test_login: true }).fetch })).toEqual({ clientId: null, testLogin: true });
    expect(await googleClientId({ base: '', fetch: backend(200, { google_client_id: 'id.apps' }).fetch })).toBe('id.apps');
  });

  it('goes to Google with a state and nonce, keeping where the page was', () => {
    const p = page('https://punland.interstellarai.net/?bundle=x#room=pub');
    startSignIn('client-1', p.location, { storage: localStorage, pending: sessionStorage });
    const to = new URL(p.assigned[0]!);
    expect(`${to.origin}${to.pathname}`).toBe(GOOGLE_AUTH);
    expect(to.searchParams.get('client_id')).toBe('client-1');
    expect(to.searchParams.get('redirect_uri')).toBe('https://punland.interstellarai.net/auth/callback');
    expect(to.searchParams.get('response_type')).toBe('code');
    const pending = JSON.parse(sessionStorage.getItem(PENDING_KEY)!);
    expect(to.searchParams.get('state')).toBe(pending.state);
    expect(to.searchParams.get('nonce')).toBe(pending.nonce);
    expect(pending.back).toBe('/?bundle=x#room=pub');
  });

  it("trades Google's answer for a session, out of the address at once", async () => {
    sessionStorage.setItem(PENDING_KEY, JSON.stringify({ state: 's1', nonce: 'n1', back: '/?bundle=x' }));
    const p = page('https://punland.interstellarai.net/#state=s1&code=google-code');
    const api = backend(200, SESSION);
    const got = await completeSignIn(p.location, p.history, { base: 'https://api', fetch: api.fetch, storage: localStorage, pending: sessionStorage, now: NOW });
    expect(got).toEqual({ session: SESSION, fresh: true });
    expect(p.replaced).toEqual(['/?bundle=x']);
    expect(api.calls).toEqual([{ url: 'https://api/auth/google', body: { code: 'google-code', nonce: 'n1' } }]);
    expect(currentSession({ storage: localStorage, now: NOW })).toEqual(SESSION);
    expect(authHeaders({ storage: localStorage, now: NOW })).toEqual({ Authorization: 'Bearer tok' });
  });

  it('refuses an answer whose state is not the one it sent', async () => {
    sessionStorage.setItem(PENDING_KEY, JSON.stringify({ state: 's1', nonce: 'n1', back: '/' }));
    const p = page('https://punland.interstellarai.net/#state=forged&code=google-code');
    const api = backend(200, SESSION);
    const got = await completeSignIn(p.location, p.history, { base: '', fetch: api.fetch, storage: localStorage, pending: sessionStorage });
    expect(got).toHaveProperty('failed');
    expect(api.calls).toEqual([]);
    expect(p.replaced).toEqual(['/']);
  });

  it("says so when Google didn't sign in, without going back", async () => {
    const p = page('https://punland.interstellarai.net/#error=access_denied&state=s1');
    const got = await completeSignIn(p.location, p.history, { base: '', fetch: backend(200, SESSION).fetch, storage: localStorage, pending: sessionStorage });
    expect(got).toHaveProperty('failed');
    expect(p.assigned).toEqual([]);
  });

  it('tells the dev site apart from a failure', async () => {
    sessionStorage.setItem(PENDING_KEY, JSON.stringify({ state: 's1', nonce: 'n1', back: '/' }));
    const p = page('https://punland-dev.pages.dev/#state=s1&code=google-code');
    const api = backend(403, { detail: 'dev-collaborators-only' });
    const got = await completeSignIn(p.location, p.history, { base: '', fetch: api.fetch, storage: localStorage, pending: sessionStorage });
    expect(got).toEqual({ refused: 'dev-only' });
    expect(localStorage.getItem(SESSION_KEY)).toBeNull();
  });

  const DIDNT_WORK = "Signing in didn't work. Please try again.";
  const UNREACHABLE = "Couldn't reach the game's server. Please try again.";

  it.each([
    ['answers no session', backend(200, { token: 'x' }).fetch, DIDNT_WORK],
    ['refuses the site', backend(403, { detail: 'sign-in is not open to this site' }).fetch, DIDNT_WORK],
    ["can't be reached", (() => Promise.reject(new TypeError('offline'))) as typeof globalThis.fetch, UNREACHABLE],
  ])('stores nothing when the backend %s', async (_case, fetch, failed) => {
    sessionStorage.setItem(PENDING_KEY, JSON.stringify({ state: 's1', nonce: 'n1', back: '/' }));
    const p = page('https://punland.interstellarai.net/#state=s1&code=google-code');
    const got = await completeSignIn(p.location, p.history, { base: '', fetch, storage: localStorage, pending: sessionStorage });
    expect(got).toEqual({ failed });
    expect(localStorage.getItem(SESSION_KEY)).toBeNull();
    expect(sessionStorage.getItem(PENDING_KEY)).toBeNull();
  });

  it('is nothing on a page that is not an answer', async () => {
    const p = page('https://punland.interstellarai.net/#annie=p1&room=pub');
    expect(await completeSignIn(p.location, p.history)).toBeNull();
    expect(p.replaced).toEqual([]);
  });

  it('forgets an expired session', () => {
    localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION));
    expect(currentSession({ storage: localStorage, now: () => SESSION.expires_at * 1000 })).toBeNull();
  });

  it("signs out, keeping none of the account's game", () => {
    localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION));
    localStorage.setItem(accountSaveKey('acc'), '{}');
    signOut({ storage: localStorage, now: NOW });
    expect(localStorage.getItem(SESSION_KEY)).toBeNull();
    expect(localStorage.getItem(accountSaveKey('acc'))).toBeNull();
  });
});

describe('sign-in flow selection (web vs Capacitor native)', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  function fakeNative(
    login: NativeGoogleSignIn['login'] = async () => 'google-id-token',
    logout: NativeGoogleSignIn['logout'] = async () => {},
  ): NativeGoogleSignIn {
    return { login, logout };
  }

  it('picks the browser redirect flow when Capacitor.isNativePlatform() is false', async () => {
    vi.spyOn(Capacitor, 'isNativePlatform').mockReturnValue(false);
    expect(isNativeAuth()).toBe(false);
    const p = page('https://punland.interstellarai.net/');
    const login = vi.fn(async () => 'unused');
    const api = backend(200, SESSION);

    const result = await signIn('web-client-1', p.location, {
      base: 'https://api',
      fetch: api.fetch,
      storage: localStorage,
      pending: sessionStorage,
      nativeGoogle: fakeNative(login),
    });

    expect(result).toBeNull();
    expect(login).not.toHaveBeenCalled();
    expect(api.calls).toEqual([]);
    expect(p.assigned).toHaveLength(1);
    expect(new URL(p.assigned[0]!).origin + new URL(p.assigned[0]!).pathname).toBe(GOOGLE_AUTH);
  });

  it('picks the native Credential Manager flow when Capacitor.isNativePlatform() is true', async () => {
    vi.spyOn(Capacitor, 'isNativePlatform').mockReturnValue(true);
    expect(isNativeAuth()).toBe(true);
    const p = page('https://localhost/');
    const seen: { clientId: string; nonce: string }[] = [];
    const login: NativeGoogleSignIn['login'] = async (clientId, nonce) => {
      seen.push({ clientId, nonce });
      return 'native-id-token';
    };
    const api = backend(200, SESSION);

    const result = await signIn('web-client-1', p.location, {
      base: 'https://api',
      fetch: api.fetch,
      storage: localStorage,
      pending: sessionStorage,
      now: NOW,
      nativeGoogle: fakeNative(login),
    });

    expect(p.assigned).toEqual([]);
    expect(seen).toHaveLength(1);
    expect(seen[0]!.clientId).toBe('web-client-1');
    expect(seen[0]!.nonce.length).toBeGreaterThanOrEqual(16);
    expect(api.calls).toEqual([
      {
        url: 'https://api/auth/google/idtoken',
        body: { credential: 'native-id-token', nonce: seen[0]!.nonce },
      },
    ]);
    expect(result).toEqual({ session: SESSION, fresh: true });
    expect(currentSession({ storage: localStorage, now: NOW })).toEqual(SESSION);
  });

  it('treats native cancellation as null and reports failures without crashing', async () => {
    const api = backend(200, SESSION);
    const cancelled = Object.assign(new Error('Google Sign-In cancelled by user'), { code: 'USER_CANCELLED' });
    expect(
      await signInNative('web-client-1', {
        base: 'https://api',
        fetch: api.fetch,
        storage: localStorage,
        native: true,
        nativeGoogle: fakeNative(async () => {
          throw cancelled;
        }),
      }),
    ).toBeNull();
    expect(api.calls).toEqual([]);

    expect(
      await signInNative('web-client-1', {
        base: 'https://api',
        fetch: api.fetch,
        storage: localStorage,
        native: true,
        nativeGoogle: fakeNative(async () => {
          throw new Error('Play Services error');
        }),
      }),
    ).toEqual({ failed: "Google didn't sign you in (Play Services error)." });

    expect(
      await signInNative('web-client-1', {
        base: 'https://api',
        fetch: api.fetch,
        storage: localStorage,
        native: true,
        nativeGoogle: {
          ...fakeNative(async () => {
            throw new Error('Google Sign-In failed: [16] Account reauth failed. The plugin retried once.');
          }),
          signing: async () => ({ packageName: 'net.interstellarai.punland', sha1: 'C4:4A' }),
        },
      }),
    ).toEqual({
      failed:
        "Google didn't sign you in (Google Sign-In failed: [16] Account reauth failed). This app: net.interstellarai.punland, SHA-1 C4:4A.",
    });

    const refused = backend(401, { detail: 'not a valid Google sign-in' });
    expect(
      await signInNative('web-client-1', {
        base: 'https://api',
        fetch: refused.fetch,
        storage: localStorage,
        native: true,
        nativeGoogle: fakeNative(async () => 'bad-token'),
      }),
    ).toHaveProperty('failed');
  });

  it('clears native Credential Manager state only when running natively', async () => {
    const logout = vi.fn(async () => {});
    await clearNativeSignIn({ native: false, nativeGoogle: fakeNative(undefined, logout) });
    expect(logout).not.toHaveBeenCalled();
    await clearNativeSignIn({ native: true, nativeGoogle: fakeNative(undefined, logout) });
    expect(logout).toHaveBeenCalledTimes(1);
  });
});
