import { beforeEach, describe, expect, it } from 'vitest';
import {
  accountSaveKey,
  authConfig,
  authHeaders,
  completeSignIn,
  currentSession,
  GOOGLE_AUTH,
  googleClientId,
  PENDING_KEY,
  SESSION_KEY,
  signOut,
  startSignIn,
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
