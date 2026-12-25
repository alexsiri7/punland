import { beforeEach, describe, expect, it } from 'vitest';
import { SAVE_KEY } from '../../src/services/save';
import { decline, declined, importLegacy, legacyGame, PLAYER_KEY } from '../../src/services/player';

// Accounts spec, "Bringing a game from before sign-in".
const OLD = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
const SAVE = { version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' };

describe('the game from before sign-in', () => {
  beforeEach(() => localStorage.clear());

  it('is none in a browser that never played', () => {
    expect(legacyGame(localStorage)).toBeNull();
  });

  it('is the old anonymous id and the save kept in this browser', () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    expect(legacyGame(localStorage)).toEqual({ player: OLD, save: SAVE });
    localStorage.setItem(PLAYER_KEY, 'not-a-uuid');
    expect(legacyGame(localStorage)).toEqual({ player: null, save: SAVE });
  });

  it('is asked about once per account', () => {
    expect(declined('a', localStorage)).toBe(false);
    decline('a', localStorage);
    expect(declined('a', localStorage)).toBe(true);
    expect(declined('b', localStorage)).toBe(false);
  });

  it('is brought in with its id and save, then forgotten here', async () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    const sent: { url: string; init: RequestInit }[] = [];
    const fetch = (async (url: string, init: RequestInit) => {
      sent.push({ url, init });
      return new Response(null, { status: 204 });
    }) as unknown as typeof globalThis.fetch;
    const legacy = legacyGame(localStorage)!;
    const got = await importLegacy(legacy, { Authorization: 'Bearer t' }, { base: 'https://api', fetch, storage: localStorage });
    expect(got).toEqual(SAVE);
    expect(sent[0]!.url).toBe('https://api/saves/import');
    expect(JSON.parse(sent[0]!.init.body as string)).toEqual({ player: OLD, game: SAVE });
    expect(localStorage.getItem(PLAYER_KEY)).toBeNull();
    expect(localStorage.getItem(SAVE_KEY)).toBeNull();
  });

  it('stays in this browser when bringing it in fails', async () => {
    localStorage.setItem(SAVE_KEY, JSON.stringify(SAVE));
    const fetch = (async () => new Response(null, { status: 503 })) as unknown as typeof globalThis.fetch;
    expect(await importLegacy(legacyGame(localStorage)!, {}, { base: '', fetch, storage: localStorage })).toBeNull();
    expect(localStorage.getItem(SAVE_KEY)).not.toBeNull();
  });

  // Bug: JSON.parse throws in legacyGame, so the server's copy is never offered.
  it.fails('still offers the old id when the save kept in this browser is corrupt', () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    localStorage.setItem(SAVE_KEY, '{not json');

    const legacy = legacyGame(localStorage);

    expect(legacy).toEqual({ player: OLD, save: null });
  });

  it('takes the server’s copy when this browser has no save of its own', async () => {
    localStorage.setItem(PLAYER_KEY, OLD);
    const sent: { url: string; init: RequestInit | undefined }[] = [];
    const fetch = (async (url: string, init?: RequestInit) => {
      sent.push({ url, init });
      return init?.method === 'POST' ? new Response(null, { status: 204 }) : Response.json(SAVE);
    }) as unknown as typeof globalThis.fetch;

    const got = await importLegacy(
      legacyGame(localStorage)!,
      { Authorization: 'Bearer t' },
      { base: 'https://api', fetch, storage: localStorage },
    );

    expect(got).toEqual(SAVE);
    expect(JSON.parse(sent[0]!.init!.body as string)).toEqual({ player: OLD });
    expect(sent[1]!.url).toBe('https://api/saves');
    expect(sent[1]!.init!.headers).toEqual({ Authorization: 'Bearer t' });
    expect(localStorage.getItem(PLAYER_KEY)).toBeNull();
  });
});
