import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { signInGate } from '../../src/app/signin';
import { SESSION_KEY } from '../../src/services/auth';
import { PLAYER_KEY } from '../../src/services/player';
import { SAVE_KEY } from '../../src/services/save';

// Accounts spec, "Bringing a game from before sign-in": what the title screen's offer says.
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

describe('the offer to bring in the game from before sign-in', () => {
  beforeEach(() => {
    document.body.innerHTML = titleScreen;
    localStorage.clear();
    localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION));
    localStorage.setItem(PLAYER_KEY, '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94');
    localStorage.setItem(SAVE_KEY, SAVE);
  });

  afterEach(() => vi.unstubAllGlobals());

  it.each([
    { check: 'finds a save', saves: async () => new Response(SAVE, { status: 200 }), warns: true },
    { check: 'finds none', saves: async () => new Response(null, { status: 204 }), warns: false },
    { check: 'answers 503', saves: async () => new Response(null, { status: 503 }), warns: true },
    { check: 'gets no answer', saves: () => Promise.reject(new TypeError('Failed to fetch')), warns: true },
  ])('warns of replacing a game: $warns when the check for the account’s save $check', async ({ saves, warns }) => {
    vi.stubGlobal('fetch', saves);

    const gate = signInGate(document);
    await vi.waitFor(() => expect(el('import-offer').hidden).toBe(false));

    expect(el('import-note').hidden).toBe(!warns);
    el('import-no').click();
    await gate;
  });
});
