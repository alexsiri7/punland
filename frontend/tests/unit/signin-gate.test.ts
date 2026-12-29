import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { signInGate } from '../../src/app/signin';
import { SESSION_KEY } from '../../src/services/auth';
import { PLAYER_KEY } from '../../src/services/player';
import { SAVE_KEY } from '../../src/services/save';

// Accounts spec, "Bringing a game from before sign-in", at the title screen.
const OLD = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
const SAVE = { version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' };
const SESSION = { token: 'tok', expires_at: 4_102_444_800, name: 'Paws', email: 'cat@example.com', site: 'prod', account: 'acc' };

/** The real title screen's markup, from index.html. */
function showTitleScreen(): void {
  const html = readFileSync('index.html', 'utf8');
  document.body.innerHTML = new DOMParser().parseFromString(html, 'text/html').body.innerHTML;
}

const element = (selector: string) => document.querySelector<HTMLElement>(selector)!;

describe('the offer of the old game at the title screen', () => {
  const calls: string[] = [];

  beforeEach(() => {
    localStorage.clear();
    calls.length = 0;
    localStorage.setItem(SESSION_KEY, JSON.stringify(SESSION));
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      calls.push(`${init?.method ?? 'GET'} ${new URL(url, 'http://localhost').pathname}`);
      return new Response(null, { status: 204 });
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    document.body.replaceChildren();
  });

  it('keeps the old game when declined, and does not ask again', async () => {
    showTitleScreen();
    const first = signInGate();
    await vi.waitFor(() => expect(element('#import-offer').hidden).toBe(false));
    element('#import-no').click();
    expect((await first)?.session).toEqual(SESSION);
    expect(localStorage.getItem(PLAYER_KEY)).toBe(OLD);
    expect(localStorage.getItem(SAVE_KEY)).toBe(JSON.stringify(SAVE));
    expect(calls).not.toContain('PUT /saves');

    showTitleScreen();
    expect((await signInGate())?.session).toEqual(SESSION);
    expect(element('#import-offer').hidden).toBe(true);
  });
});
