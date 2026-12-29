import { beforeEach, describe, expect, it } from 'vitest';
import type { SaveGame } from '../../src/domain/save';
import { SAVE_KEY } from '../../src/services/save';
import { decline, declined, forgetLegacy, importLegacy, legacyGame, PLAYER_KEY } from '../../src/services/player';

// Accounts spec, "Bringing a game from before sign-in".
const OLD = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
const SAVE: SaveGame = { version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' };

describe('the game from before sign-in', () => {
  beforeEach(() => localStorage.clear());

  it('is none in a browser that never played', () => {
    expect(legacyGame(localStorage)).toBeNull();
  });

  it('counts only a readable save, never an old id alone or an unreadable save', () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    expect(legacyGame(localStorage)).toBeNull();
    localStorage.setItem(SAVE_KEY, '{not json');
    expect(legacyGame(localStorage)).toBeNull();
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    expect(legacyGame(localStorage)).toEqual(SAVE);
    localStorage.removeItem(PLAYER_KEY);
    expect(legacyGame(localStorage)).toEqual(SAVE);
  });

  it('is asked about once per account', () => {
    expect(declined('a', localStorage)).toBe(false);
    decline('a', localStorage);
    expect(declined('a', localStorage)).toBe(true);
    expect(declined('b', localStorage)).toBe(false);
  });

  it('is brought in with PUT /saves, then forgotten here', async () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    const sent: { url: string; init: RequestInit }[] = [];
    const fetch = (async (url: string, init: RequestInit) => {
      sent.push({ url, init });
      return new Response(null, { status: 204 });
    }) as unknown as typeof globalThis.fetch;
    const legacy = legacyGame(localStorage)!;
    const ok = await importLegacy(legacy, { Authorization: 'Bearer t' }, { base: 'https://api', fetch, storage: localStorage });
    expect(ok).toBe(true);
    expect(sent[0]!.url).toBe('https://api/saves');
    expect(sent[0]!.init.method).toBe('PUT');
    expect(JSON.parse(sent[0]!.init.body as string)).toEqual(SAVE);
    expect(localStorage.getItem(PLAYER_KEY)).toBeNull();
    expect(localStorage.getItem(SAVE_KEY)).toBeNull();
  });

  it('stays in this browser when bringing it in fails', async () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    const fetch = (async () => new Response(null, { status: 503 })) as unknown as typeof globalThis.fetch;
    expect(await importLegacy(legacyGame(localStorage)!, {}, { base: '', fetch, storage: localStorage })).toBe(false);
    expect(localStorage.getItem(PLAYER_KEY)).toBe(OLD);
    expect(localStorage.getItem(SAVE_KEY)).toBe(JSON.stringify(SAVE));
  });

  it('forgets both the old id and the save', () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    forgetLegacy(localStorage);
    expect(localStorage.getItem(PLAYER_KEY)).toBeNull();
    expect(localStorage.getItem(SAVE_KEY)).toBeNull();
  });
});
