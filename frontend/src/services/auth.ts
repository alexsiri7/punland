// Sign-in with Google (accounts spec). Nothing is played before it.
//
// In the browser, the page goes to Google's OpenID Connect sign-in (the authorization-code flow),
// so no Google script ever runs on this page and the CSP needs no Google origin: it is a top-level
// navigation. Google sends the browser back to /auth/callback?code=…&state=… (the one address
// registered with the OAuth client, per site); that page (public/auth/callback.html) moves the
// answer into the fragment of the game's page at once. The code, with the nonce this page made up,
// goes to the backend (POST /auth/google), which trades it with the client secret for Google's ID
// token, checks it, and answers with its own session, sent back as `Authorization: Bearer` on every
// save and chat turn.
//
// In the native Capacitor app (Android), Google blocks OAuth inside embedded WebViews, so sign-in
// uses Android Credential Manager via `@capgo/capacitor-social-login` to obtain a Google ID token
// for the same web client id with a fresh nonce, and trades it at POST /auth/google/idtoken for
// the same production session. The session is kept in localStorage; nothing of Google's is kept.
//
// The client id is the backend's (GET /auth/config), so it is set in one place, and null there
// means sign-in isn't set up yet.

import { Capacitor, registerPlugin } from '@capacitor/core';
import { apiBase } from './api';
import { safeLocalStorage } from './storage';

export const SESSION_KEY = 'punland.session.v1';
/** Where the page was and what it asked Google, kept across the trip to Google and back. */
export const PENDING_KEY = 'punland.signin.v1';
export const GOOGLE_AUTH = 'https://accounts.google.com/o/oauth2/v2/auth';

export interface Session {
  token: string;
  /** Epoch seconds. */
  expires_at: number;
  name: string;
  email: string;
  site: 'prod' | 'dev';
  /** An opaque id of the account, for keying what this browser keeps of it. */
  account: string;
}

interface Pending {
  state: string;
  nonce: string;
  /** The path, query and fragment to come back to (never the Annie token: that is stripped first). */
  back: string;
}

export type SignInResult =
  | { session: Session; fresh: boolean }
  | { refused: 'dev-only' }
  | { failed: string }
  | null;

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null;

function isSession(value: unknown): value is Session {
  return (
    isObject(value) &&
    typeof value.token === 'string' &&
    typeof value.expires_at === 'number' &&
    typeof value.name === 'string' &&
    typeof value.email === 'string' &&
    (value.site === 'prod' || value.site === 'dev') &&
    typeof value.account === 'string'
  );
}

function sessionStore(): Storage | null {
  try {
    return globalThis.sessionStorage ?? null;
  } catch {
    return null;
  }
}

function randomToken(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(24));
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

export interface NativeGoogleSignIn {
  /** Requests a Google ID token for `clientId` carrying `nonce`, via Android Credential Manager. */
  login(clientId: string, nonce: string): Promise<string | null>;
  /** Clears native Credential Manager sign-in state on sign-out. */
  logout(): Promise<void>;
  /** The installed app's package and signing SHA-1, which Google matches to an Android OAuth client. */
  signing?(): Promise<{ packageName: string; sha1: string } | null>;
}

const SigningInfo = registerPlugin<{ get(): Promise<{ packageName: string; sha1: string }> }>('SigningInfo');

let initializedClientId: string | null = null;

const capacitorGoogleSignIn: NativeGoogleSignIn = {
  async login(clientId: string, nonce: string): Promise<string | null> {
    const { SocialLogin } = await import('@capgo/capacitor-social-login');
    if (initializedClientId !== clientId) {
      await SocialLogin.initialize({
        google: {
          webClientId: clientId,
          mode: 'online',
          skipAuthOnlyAuthorizationAfterSignIn: true,
        },
      });
      initializedClientId = clientId;
    }
    const res = await SocialLogin.login({ provider: 'google', options: { nonce } });
    if (res.provider !== 'google' || res.result.responseType !== 'online') return null;
    return res.result.idToken || null;
  },
  async logout(): Promise<void> {
    const { SocialLogin } = await import('@capgo/capacitor-social-login');
    await SocialLogin.logout({ provider: 'google' });
  },
  async signing() {
    try {
      return await SigningInfo.get();
    } catch {
      return null;
    }
  },
};

export interface AuthOptions {
  base: string;
  fetch: typeof globalThis.fetch;
  storage: Storage | null;
  pending: Storage | null;
  now: () => number;
  native: boolean;
  nativeGoogle: NativeGoogleSignIn;
}

function defaults(options: Partial<AuthOptions>): AuthOptions {
  return {
    base: options.base ?? apiBase(),
    fetch: options.fetch ?? globalThis.fetch.bind(globalThis),
    storage: options.storage === undefined ? safeLocalStorage() : options.storage,
    pending: options.pending === undefined ? sessionStore() : options.pending,
    now: options.now ?? (() => Date.now()),
    native: options.native ?? Capacitor.isNativePlatform(),
    nativeGoogle: options.nativeGoogle ?? capacitorGoogleSignIn,
  };
}

/** Whether this runtime uses Capacitor's native Google sign-in instead of the browser redirect. */
export function isNativeAuth(native: boolean = Capacitor.isNativePlatform()): boolean {
  return native;
}

export interface AuthConfig {
  /** The Google client id to sign in with; null while sign-in isn't set up. */
  clientId: string | null;
  /** A local backend that signs in without Google (development only). */
  testLogin: boolean;
}

/** How this page can sign in. Throws when the backend can't be reached. */
export async function authConfig(options: Partial<AuthOptions> = {}): Promise<AuthConfig> {
  const { base, fetch } = defaults(options);
  const res = await fetch(`${base}/auth/config`, { signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new Error(`auth config: ${res.status}`);
  const body: unknown = await res.json();
  const id = isObject(body) ? body.google_client_id : null;
  return {
    clientId: typeof id === 'string' && id !== '' ? id : null,
    testLogin: isObject(body) && body.test_login === true,
  };
}

/** The Google client id to sign in with; null while sign-in isn't set up. */
export async function googleClientId(options: Partial<AuthOptions> = {}): Promise<string | null> {
  return (await authConfig(options)).clientId;
}

/** Signs in without Google, against a local backend that allows it (development only). */
export async function testSignIn(sub: string, options: Partial<AuthOptions> = {}): Promise<Session | null> {
  const { base, fetch, storage } = defaults(options);
  const res = await fetch(`${base}/auth/test`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ sub, name: 'Test player' }),
  });
  const session: unknown = res.ok ? await res.json() : null;
  if (!isSession(session)) return null;
  storage?.setItem(SESSION_KEY, JSON.stringify(session));
  return session;
}

/** The session this browser keeps, expired or not. */
function storedSession(storage: Storage | null): Session | null {
  try {
    const session: unknown = JSON.parse(storage?.getItem(SESSION_KEY) ?? 'null');
    return isSession(session) ? session : null;
  } catch {
    return null;
  }
}

/** This browser's session, while it lasts (with a minute to spare). */
export function currentSession(options: Partial<AuthOptions> = {}): Session | null {
  const { storage, now } = defaults(options);
  const session = storedSession(storage);
  return session && session.expires_at * 1000 - 60_000 > now() ? session : null;
}

/**
 * Whether this browser is still `account`'s: not signed out, nor signed in as someone else, in
 * another tab. An expired session still counts, so a long game goes on being saved here.
 */
export function holdsAccount(account: string, options: Partial<AuthOptions> = {}): boolean {
  return storedSession(defaults(options).storage)?.account === account;
}

/** Where this browser records that an account's data was deleted: a mark that changes each time. */
const deletionKey = (account: string) => `punland.deleted.v1.${account}`;

function deletionMark(account: string, storage: Storage | null): string | null {
  try {
    return storage?.getItem(deletionKey(account)) ?? null;
  } catch {
    return null;
  }
}

/**
 * For a page that goes on running as `account`: answers, each time it is asked, whether it may
 * still act as them. Not once another tab has signed out or in as someone else, and never again
 * once their data is deleted in this browser, even if they then sign back in: what the page holds
 * is from before the deletion. A plain sign-out and sign-in again leaves it be.
 */
export function accountHold(account: string, options: Partial<AuthOptions> = {}): () => boolean {
  const { storage } = defaults(options);
  const mark = deletionMark(account, storage);
  return () => holdsAccount(account, options) && deletionMark(account, storage) === mark;
}

/** The headers that say who is playing: the session, if any. */
export function authHeaders(options: Partial<AuthOptions> = {}): Record<string, string> {
  const session = currentSession(options);
  return session ? { Authorization: `Bearer ${session.token}` } : {};
}

export const CALLBACK_PATH = '/auth/callback';

/** Where Google sends the sign-in back to: this site's /auth/callback, which the OAuth client lists. */
export function redirectUri(location: Location | URL): string {
  return `${location.origin}${CALLBACK_PATH}`;
}

/** Goes to Google to sign in; the page comes back to completeSignIn. */
export function startSignIn(clientId: string, location: Location, options: Partial<AuthOptions> = {}): void {
  const { pending } = defaults(options);
  const state = randomToken();
  const nonce = randomToken();
  const back = `${location.pathname}${location.search}${location.hash}`;
  try {
    pending?.setItem(PENDING_KEY, JSON.stringify({ state, nonce, back } satisfies Pending));
  } catch {
    // Without sessionStorage the answer can't be checked against its state: completeSignIn refuses it.
  }
  const url = new URL(GOOGLE_AUTH);
  url.search = new URLSearchParams({
    client_id: clientId,
    redirect_uri: redirectUri(location),
    response_type: 'code',
    scope: 'openid email profile',
    nonce,
    state,
    prompt: 'select_account',
  }).toString();
  location.assign(url.toString());
}

async function exchangeSession(
  url: string,
  payload: Record<string, string>,
  opts: AuthOptions,
): Promise<SignInResult> {
  try {
    const res = await opts.fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (res.status === 403) {
      const body: unknown = await res.json().catch(() => null);
      if (isObject(body) && body.detail === 'dev-collaborators-only') return { refused: 'dev-only' };
    }
    if (!res.ok) return { failed: "Signing in didn't work. Please try again." };
    const session: unknown = await res.json();
    if (!isSession(session)) return { failed: "Signing in didn't work. Please try again." };
    try {
      opts.storage?.setItem(SESSION_KEY, JSON.stringify(session));
    } catch {
      // Blocked storage: signed in for this page load only.
    }
    return { session, fresh: true };
  } catch {
    return { failed: "Couldn't reach the game's server. Please try again." };
  }
}

function isCancelled(error: unknown): boolean {
  if (!isObject(error)) return false;
  if (error.code === 'USER_CANCELLED') return true;
  return typeof error.message === 'string' && /cancel/i.test(error.message);
}

/**
 * Signs in with Google via Android Credential Manager (Capacitor native app): obtains a Google ID
 * token for the existing web client id with a fresh nonce and trades it at POST /auth/google/idtoken.
 */
export async function signInNative(clientId: string, options: Partial<AuthOptions> = {}): Promise<SignInResult> {
  const opts = defaults(options);
  const nonce = randomToken();
  let credential: string | null;
  try {
    credential = await opts.nativeGoogle.login(clientId, nonce);
  } catch (error) {
    if (isCancelled(error)) return null;
    // Android's own reason (a missing OAuth client, no Google account, Play services) and this copy's
    // package and signing SHA-1, the pair an Android OAuth client must name, say what to fix.
    const message = isObject(error) && typeof error.message === 'string' ? error.message.trim() : '';
    const reason = (message.split('.')[0] ?? '').trim().slice(0, 120);
    const signing = (await opts.nativeGoogle.signing?.().catch(() => null)) ?? null;
    const app = signing ? ` This app: ${signing.packageName}, SHA-1 ${signing.sha1}.` : '';
    return { failed: `Google didn't sign you in${reason ? ` (${reason})` : ''}.${app}` };
  }
  if (!credential) return { failed: "Google didn't sign you in." };
  return exchangeSession(`${opts.base}/auth/google/idtoken`, { credential, nonce }, opts);
}

/**
 * Starts Google sign-in using the right flow for this runtime: native Credential Manager inside
 * Capacitor (`Capacitor.isNativePlatform()`), and the browser OAuth redirect everywhere else.
 */
export async function signIn(
  clientId: string,
  location: Location,
  options: Partial<AuthOptions> = {},
): Promise<SignInResult> {
  const opts = defaults(options);
  if (opts.native) return signInNative(clientId, opts);
  startSignIn(clientId, location, opts);
  return null;
}

/**
 * Finishes a sign-in when the page is Google's answer, as /auth/callback hands it on (#code=… or
 * #error=…): strips it from the address at once, checks its state, and trades the code for a session. Null when the page
 * isn't an answer. Never goes back to Google by itself, so a refusal can't loop.
 */
export async function completeSignIn(
  location: Location,
  history: History,
  options: Partial<AuthOptions> = {},
): Promise<SignInResult> {
  const params = new URLSearchParams(location.hash.replace(/^#/, ''));
  if (!params.has('code') && !params.has('error')) return null;
  const opts = defaults(options);
  let pending: Pending | null = null;
  try {
    const raw = opts.pending?.getItem(PENDING_KEY);
    opts.pending?.removeItem(PENDING_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : null;
    if (isObject(parsed) && typeof parsed.state === 'string' && typeof parsed.nonce === 'string' && typeof parsed.back === 'string') {
      pending = { state: parsed.state, nonce: parsed.nonce, back: parsed.back };
    }
  } catch {
    pending = null;
  }
  // Back to where the page was (only a same-origin path), and the token out of the address.
  const back = pending?.back.startsWith('/') && !pending.back.startsWith('//') ? pending.back : '/';
  history.replaceState(null, '', back);

  if (params.has('error')) return { failed: "Google didn't sign you in." };
  const code = params.get('code');
  if (!pending || params.get('state') !== pending.state || !code) {
    return { failed: 'That sign-in had expired. Please sign in again.' };
  }
  return exchangeSession(`${opts.base}/auth/google`, { code, nonce: pending.nonce }, opts);
}

/** Clears native Credential Manager sign-in state when running in Capacitor; no-op on the web. */
export async function clearNativeSignIn(options: Partial<AuthOptions> = {}): Promise<void> {
  const opts = defaults(options);
  if (!opts.native) return;
  try {
    await opts.nativeGoogle.logout();
  } catch {
    // Best-effort: local session is already cleared.
  }
}

/** Signs out: forgets the session and what this browser kept of the account's game. */
export function signOut(options: Partial<AuthOptions> = {}): void {
  const { storage } = defaults(options);
  try {
    const session = storedSession(storage);
    storage?.removeItem(SESSION_KEY);
    if (session) storage?.removeItem(accountSaveKey(session.account));
  } catch {
    // ignore
  }
}

/**
 * Once `account`'s data is deleted: records it, so no page open since before saves it again
 * (accountHold), signs them out if they are the ones signed in, and forgets their game. Another
 * account's session and game stay.
 */
export function forgetAccount(account: string, options: Partial<AuthOptions> = {}): void {
  try {
    defaults(options).storage?.setItem(deletionKey(account), randomToken());
  } catch {
    // Storage full or blocked: signing out still stops open pages until the account signs in again.
  }
  if (holdsAccount(account, options)) return signOut(options);
  try {
    defaults(options).storage?.removeItem(accountSaveKey(account));
  } catch {
    // ignore
  }
}

/** Where this browser keeps its copy of an account's save. */
export function accountSaveKey(account: string): string {
  return `punland.save.v2.${account}`;
}
