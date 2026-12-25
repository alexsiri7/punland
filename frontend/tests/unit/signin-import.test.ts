import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { signInGate } from '../../src/app/signin';
import { SESSION_KEY } from '../../src/services/auth';
import { PLAYER_KEY } from '../../src/services/player';
import { SAVE_KEY } from '../../src/services/save';

// Accounts spec, "Bringing a game from before sign-in": what the title screen offers.
const OLD = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
const SAVE = JSON.stringify({ version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' });
const SESSION = {
  token: 't',
  expires_at: 4_102_444_800,
  name: 'E2E Cat',
  email: 'cat@example.com',
  site: 'prod',
  account: 'acc',
};

const page = new DOMParser().parseFromString(readFileSync('index.html', 'utf8'), 'text/html');
const titleScreen = page.querySelector('#title-screen')!.outerHTML;

const el = (id: string) => document.querySelector<HTMLElement>(`#${id}`)!;

let requests: { method: string; path: string }[] = [];

/** The backend: GET /saves answers as `saves` says, anything else 204. */
function backend(saves: () => Response | Promise<Response>): void {
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const request = { method: init?.method ?? 'GET', path: new URL(url).pathname };
    requests.push(request);
    return request.method === 'GET' && request.path === '/saves' ? saves() : new Response(null, { status: 204 });
  });
}

const accountSave = () => new Response(SAVE, { status: 200 });
const noAccountSave = () => new Response(null, { status: 204 });

describe('the offer to bring in the game from before sign-in', () => {
  beforeEach(() => {
    requests = [];
    document.body.innerHTML = titleScreen;
    localStorage.clear();
    localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION));
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, SAVE);
  });

  afterEach(() => vi.unstubAllGlobals());

  it.each([
    { account: 'has a save', saves: accountSave, warns: true },
    { account: 'has no save', saves: noAccountSave, warns: false },
  ])('warns of replacing only when it should: the account $account', async ({ saves, warns }) => {
    backend(saves);

    const gate = signInGate(document);
    await vi.waitFor(() => expect(el('import-offer').hidden).toBe(false));

    expect(el('import-note').hidden).toBe(!warns);
    el('import-no').click();
    await gate;
  });

  // Bug: signin.ts takes a failed check for "no save", so accepting can overwrite the account's game unannounced.
  it.fails.each([
    { check: 'answers 503', saves: () => new Response(null, { status: 503 }) },
    { check: 'cannot be reached', saves: () => Promise.reject(new TypeError('Failed to fetch')) },
  ])('is never made without a warning when the check for the account’s save $check', async ({ saves }) => {
    backend(saves);
    const offer = el('import-offer');
    const note = el('import-note');

    const gate = signInGate(document);
    await Promise.race([gate, vi.waitFor(() => expect(offer.hidden).toBe(false))]);

    expect(!offer.hidden && note.hidden).toBe(false);
  });

  it('keeps the old game when declined, and is not made again', async () => {
    backend(noAccountSave);
    const gate = signInGate(document);
    await vi.waitFor(() => expect(el('import-offer').hidden).toBe(false));

    el('import-no').click();
    await gate;

    expect(localStorage.getItem(PLAYER_KEY)).toBe(OLD);
    expect(localStorage.getItem(SAVE_KEY)).toBe(SAVE);
    expect(requests.filter((r) => r.path === '/saves/import')).toEqual([]);

    document.body.innerHTML = titleScreen;
    expect(await signInGate(document)).toEqual(SESSION);
    expect(el('import-offer').hidden).toBe(true);
  });
});
